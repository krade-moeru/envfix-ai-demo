# -*- coding: utf-8 -*-
"""
debug_plugin.py —— 调试建议插件
职责分层：
  1) 环境信息层(EnvInfo)：读取 std.json + 实时探测当前解释器/pip 包，即"查找软件的相关信息"
  2) 建议引擎(SuggestionEngine)：规则ID -> 可执行调试建议
  3) 插件主类(DebugPlugin)：听取报错反馈 -> 调用 d3.parse_error -> 生成建议 -> 记录历史(迭代调试)
依赖：同目录下 d3.py（解析层）、std.json（环境信息，可选）
"""
import json
import os
import platform
import subprocess
import sys
import datetime
from pathlib import Path

from d3 import parse_error  # 复用你的解析层


# ============================================================
# 一、环境信息层：查找软件/环境信息
# ============================================================
class EnvInfo:
    def __init__(self, json_path: str = "std.json", probe_packages: bool = True):
        self.os_name = "Windows"
        self.os_version = ""
        self.arch = "AMD64"
        self.python_version = ""
        self.python_exe = ""
        self.is_venv = False
        self.packages = {}  # {包名小写: 版本}
        self._load_json(json_path)
        self._probe()
        if probe_packages:
            self._probe_packages()

    def _load_json(self, json_path: str):
        """从 std.json 读入静态环境信息（你已提供）"""
        p = Path(json_path)
        if not p.exists():
            print(f"[EnvInfo] 未找到 {json_path}，仅使用实时探测结果")
            return
        data = json.loads(p.read_text(encoding="utf-8"))
        si = data.get("system_info", {})
        pi = data.get("python_info", {})
        self.os_name = si.get("os_name", self.os_name)
        self.os_version = si.get("os_version", self.os_version)
        self.arch = si.get("arch", self.arch)
        self.python_version = pi.get("version_full", self.python_version)
        self.python_exe = pi.get("executable_path", self.python_exe)
        self.is_venv = pi.get("is_virtual_env", self.is_venv)
        self.packages = {pkg["name"].lower(): pkg["version"]
                         for pkg in data.get("packages", [])}

    def _probe(self):
        """实时探测（比 std.json 更新鲜）"""
        try:
            self.python_version = sys.version.split()[0]
            self.python_exe = sys.executable
            self.is_venv = (hasattr(sys, "base_prefix")
                            and sys.base_prefix != sys.prefix)
        except Exception:
            pass
        try:
            self.os_version = platform.version()
            self.arch = platform.machine()
        except Exception:
            pass

    def _probe_packages(self):
        """用 '当前解释器 -m pip list' 实时拉取已装包（若可用）"""
        try:
            out = subprocess.run(
                [sys.executable, "-m", "pip", "list", "--format=json"],
                capture_output=True, text=True, timeout=30,
            ).stdout
            live = json.loads(out)
            self.packages.update({p["name"].lower(): p["version"] for p in live})
        except Exception as exc:  # 网络/环境不可用时静默降级
            print(f"[EnvInfo] pip list 探测失败（已回退到 std.json）：{exc}")

    # ---------- 对外"查找软件信息"接口 ----------
    def list_packages(self) -> dict:
        """返回全部已安装包（std.json 与实时探测合并结果）"""
        return dict(sorted(self.packages.items()))

    def find_package(self, name: str):
        """按名查包：返回版本或 None（不区分大小写，支持子串）"""
        name = name.lower()
        if name in self.packages:
            return self.packages[name]
        for k, v in self.packages.items():
            if name in k:
                return v
        return None

    def describe(self) -> str:
        """一句话环境摘要，用于给建议兜底"""
        venv_txt = "虚拟环境" if self.is_venv else "全局环境"
        return (f"{self.os_name} {self.os_version} / {self.arch} / "
                f"Python {self.python_version}（{venv_txt}）")


# ============================================================
# 二、建议引擎：规则ID -> 调试建议
# ============================================================
class SuggestionEngine:
    def __init__(self, env: EnvInfo):
        self.env = env

    def build(self, diag: dict) -> dict:
        """输入 parse_error 的结构化结果，输出调试建议"""
        rule_id = diag.get("rule_id", "")
        entities = diag.get("match_entities") or ()
        pkg = entities[0] if entities else None

        if not diag.get("is_matched"):
            return self._unknown(diag)

        builder = getattr(self, f"_s_{rule_id}", None)
        if builder is None:
            return self._fallback(diag)
        try:
            return builder(diag, pkg)
        except Exception:
            return self._fallback(diag)

    # ---------- 各规则的具体建议（重点：结合环境信息定制） ----------
    def _s_E001(self, diag, pkg):
        """ModuleNotFoundError"""
        steps = [f"在报错对应的环境里执行：{sys.executable} -m pip install {pkg}"]
        if self.env.is_venv:
            steps.insert(0, f"确认当前已激活虚拟环境（{self.env.python_exe}）")
        installed = self.env.find_package(pkg)
        if installed:
            steps.append(f"注意：std.json 显示 {pkg} 已装 {installed}，但报错仍找不到，"
                         "说明解释器不一致——请核对运行程序的 Python 与安装包的 Python 是否同一个")
        return {
            "summary": f"安装缺失依赖包 {pkg}",
            "category": diag["error_category"], "risk": diag["risk_level"],
            "steps": steps, "root_cause": diag["root_cause"],
        }

    def _s_E002(self, diag, pkg):
        return {
            "summary": "修复 PATH 环境变量",
            "category": diag["error_category"], "risk": diag["risk_level"],
            "steps": [
                "命令行执行 where python，确认 Python 是否真的装好",
                "未装则重装并勾选 Add Python to PATH",
                "已装则把 Python 安装目录加入系统 PATH（设置->系统->关于->高级系统设置->环境变量）",
                "改完 PATH 后重开一个终端再试",
            ], "root_cause": diag["root_cause"],
        }

    def _s_E003(self, diag, pkg):
        name = "目标包" if not pkg else pkg.split(".")[0]
        return {
            "summary": f"排查 {name} 的导入/版本问题",
            "category": diag["error_category"], "risk": diag["risk_level"],
            "steps": [
                f"{sys.executable} -m pip show {name} 查看实际版本",
                "对比你的代码所需 API 与已装版本是否一致（版本过旧/过新都可能 import 失败）",
                "存在循环导入时，把 import 移到函数内部或模块底部",
            ], "root_cause": diag["root_cause"],
        }

    def _s_E004(self, diag, pkg):
        return {
            "summary": "检查语法与 Python 版本兼容性",
            "category": diag["error_category"], "risk": diag["risk_level"],
            "steps": [
                f"当前环境 Python {self.env.python_version}，确认报错行用的是该版本支持的语法",
                "常用坑：walrus(:=) 需 3.8+，match/case 需 3.10+，f-string 嵌套等",
                "把报错行及其上下文贴给 AI 或对照官方文档确认写法",
            ], "root_cause": diag["root_cause"],
        }

    def _s_E005(self, diag, pkg):
        return {
            "summary": "以管理员权限重试",
            "category": diag["error_category"], "risk": diag["risk_level"],
            "steps": [
                "安装包/写系统目录（如 C:\\Program Files）时，右键终端选择'以管理员身份运行'",
                "或把虚拟环境/项目放在用户目录下，避免写入受保护目录",
            ], "root_cause": diag["root_cause"],
        }

    def _s_E006(self, diag, pkg):
        return {
            "summary": "统一编码为 UTF-8（Windows 默认 GBK 导致冲突）",
            "category": diag["error_category"], "risk": diag["risk_level"],
            "steps": [
                "运行前设置：set PYTHONIOENCODING=utf-8",
                "读文件时显式指定：open(path, encoding='utf-8')",
                "检查项目是否含中文路径/中文用户名（std.json 显示路径为 C:\\Users\\Test）",
            ], "root_cause": diag["root_cause"],
        }

    def _s_E007(self, diag, pkg):
        return {
            "summary": "安装 VC++ 运行库 / 核对位数",
            "category": diag["error_category"], "risk": diag["risk_level"],
            "steps": [
                "安装 Microsoft Visual C++ Redistributable（x64，对应你的 " + self.env.arch + "）",
                "检查包位数与 Python 位数是否一致（AMD64 就装 64 位包）",
            ], "root_cause": diag["root_cause"],
        }

    def _s_E008(self, diag, pkg):
        return {
            "summary": "核对工作目录与文件路径",
            "category": diag["error_category"], "risk": diag["risk_level"],
            "steps": [
                "先打印 os.getcwd() 看程序实际工作目录",
                "文件不在当前目录时，改用绝对路径或相对项目根目录的路径",
                "IDE 里把 Run/Debug 的 Working directory 改成项目目录",
            ], "root_cause": diag["root_cause"],
        }

    def _s_E009(self, diag, pkg):
        return {
            "summary": "放开 PowerShell 执行策略",
            "category": diag["error_category"], "risk": diag["risk_level"],
            "steps": [
                "以管理员身份打开 PowerShell，执行：",
                "Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser",
                "或改用 cmd 激活：venv\\Scripts\\activate.bat",
            ], "root_cause": diag["root_cause"],
        }

    def _s_E010(self, diag, pkg):
        return {
            "summary": "解决依赖版本冲突",
            "category": diag["error_category"], "risk": diag["risk_level"],
            "steps": [
                f"{sys.executable} -m pip check 找出冲突链",
                "将冲突包固定到兼容版本，或新建干净虚拟环境重新安装",
                f"std.json 显示当前含 numpy {self.env.packages.get('numpy','?')}、pandas {self.env.packages.get('pandas','?')}，供对照",
            ], "root_cause": diag["root_cause"],
        }

    def _s_E011(self, diag, pkg):
        port = diag.get("match_entities") or "占用的端口"
        return {
            "summary": "释放被占用端口",
            "category": diag["error_category"], "risk": diag["risk_level"],
            "steps": [
                "netstat -ano | findstr :<端口号> 找到占用进程 PID",
                "taskkill /PID <PID> /F 结束进程",
                "或让应用改用其他端口（streamlit 可用 --server.port）",
            ], "root_cause": diag["root_cause"],
        }

    def _s_E012(self, diag, pkg):
        return {
            "summary": "升级 pip",
            "category": diag["error_category"], "risk": diag["risk_level"],
            "steps": [
                f"{sys.executable} -m pip install --upgrade pip",
                "用 python -m pip 而非裸 pip，可避开 PATH 指向其他解释器的问题",
            ], "root_cause": diag["root_cause"],
        }

    def _s_E013(self, diag, pkg):
        return {
            "summary": "换源 + 核对版本支持",
            "category": diag["error_category"], "risk": diag["risk_level"],
            "steps": [
                f"当前 Python {self.env.python_version}，确认该包是否支持此版本",
                "换国内镜像重装：pip install {pkg} -i https://pypi.tuna.tsinghua.edu.cn/simple",
                "确认包名拼写是否正确（大小写、连字符）",
            ], "root_cause": diag["root_cause"],
        }

    def _s_E014(self, diag, pkg):
        return {
            "summary": "解决下载超时",
            "category": diag["error_category"], "risk": diag["risk_level"],
            "steps": [
                "加长超时：pip install {pkg} --timeout 120",
                "换国内镜像：-i https://pypi.tuna.tsinghua.edu.cn/simple",
                "多次超时可配置持久镜像：pip config set global.index-url https://pypi.tuna.tsinghua.edu.cn/simple",
            ], "root_cause": diag["root_cause"],
        }

    def _s_E015(self, diag, pkg):
        return {
            "summary": "加大递归限制或改迭代",
            "category": diag["error_category"], "risk": diag["risk_level"],
            "steps": [
                "临时加大：import sys; sys.setrecursionlimit(10000)",
                "大数据量下更稳妥的是把递归改写为循环/栈显式模拟",
            ], "root_cause": diag["root_cause"],
        }

    def _s_E016(self, diag, pkg):
        return {
            "summary": "绕过 SSL 证书校验（校园网/代理场景）",
            "category": diag["error_category"], "risk": diag["risk_level"],
            "steps": [
                "pip install --trusted-host pypi.org --trusted-host files.pythonhosted.org {pkg}",
                "或直接换国内镜像源（不走海外证书链）",
                "若在公司代理环境，还需配置 pip 代理：--proxy http://<代理地址>",
            ], "root_cause": diag["root_cause"],
        }

    def _s_E017(self, diag, pkg):
        return {
            "summary": "重配 IDE 内嵌解释器",
            "category": diag["error_category"], "risk": diag["risk_level"],
            "steps": [
                f"在 IDE 设置里把解释器路径指到 {self.env.python_exe}",
                "删除损坏的 IDE 配置缓存（如 PyCharm 的 .idea），再重新加载项目",
            ], "root_cause": diag["root_cause"],
        }

    def _s_E018(self, diag, pkg):
        return {
            "summary": f"重装 {pkg}（其底层 DLL 缺失/不匹配）",
            "category": diag["error_category"], "risk": diag["risk_level"],
            "steps": [
                f"{sys.executable} -m pip install --force-reinstall {pkg}",
                "确认已安装 VC++ Redistributable，且包位数与 " + self.env.arch + " 一致",
            ], "root_cause": diag["root_cause"],
        }

    def _s_E019(self, diag, pkg):
        return {
            "summary": "安装 C++ 编译环境",
            "category": diag["error_category"], "risk": diag["risk_level"],
            "steps": [
                "下载并安装 Microsoft C++ Build Tools（勾选'使用 C++ 的桌面开发'）",
                "或尽量找该包的预编译 wheel（.whl），避免本地编译",
            ], "root_cause": diag["root_cause"],
        }

    def _s_E020(self, diag, pkg):
        return {
            "summary": "修复源码文件编码损坏",
            "category": diag["error_category"], "risk": diag["risk_level"],
            "steps": [
                "用支持编码选择的编辑器重新保存为 UTF-8（无 BOM）",
                "检查文件是否被二进制工具破坏，必要时从版本库恢复",
            ], "root_cause": diag["root_cause"],
        }

    # ---------- 兜底 ----------
    def _unknown(self, diag):
        return {
            "summary": "规则库未覆盖，需要 AI 兜底",
            "category": diag["error_category"], "risk": diag["risk_level"],
            "steps": [
                "当前 20 条规则无匹配，请把完整报错+运行环境(" + self.env.describe() + ")交给大模型分析",
                "若此类报错高频出现，建议补充进 ERROR_RULES（规则模式须是报错原文固定片段）",
            ], "root_cause": diag["root_cause"],
        }

    def _fallback(self, diag):
        return {
            "summary": f"已识别为 {diag['error_type']}",
            "category": diag["error_category"], "risk": diag["risk_level"],
            "steps": [f"根因：{diag['root_cause']}；请结合上方根因给出处理方案"],
            "root_cause": diag["root_cause"],
        }


# ============================================================
# 三、插件主类：听取反馈 -> 建议 -> 记录历史（迭代调试）
# ============================================================
class DebugPlugin:
    def __init__(self, env: EnvInfo = None, llm_fallback=None):
        self.env = env or EnvInfo()
        self.engine = SuggestionEngine(self.env)
        self.history = []                 # 反馈与建议的历史记录
        self.llm_fallback = llm_fallback  # 预留：可传入大模型兜底函数
        self.session_start = datetime.datetime.now().isoformat(timespec="seconds")

    def handle_feedback(self, error_text: str) -> dict:
        """听取一条报错反馈，返回完整调试记录（诊断+建议）"""
        diag = parse_error(error_text)
        suggestion = self.engine.build(diag)
        record = {
            "timestamp": datetime.datetime.now().isoformat(timespec="seconds"),
            "input": error_text.strip(),
            "diag": diag,
            "suggestion": suggestion,
        }
        self.history.append(record)
        # 未知错误且有兜底函数时自动调用（可选）
        if not diag["is_matched"] and self.llm_fallback:
            record["suggestion"]["steps"].append(
                self.llm_fallback(error_text, self.env.describe()))
        return record

    def get_debug_report(self) -> dict:
        """对本次会话的历史反馈做统计，方便迭代调试总结"""
        total = len(self.history)
        matched = sum(1 for h in self.history if h["diag"]["is_matched"])
        by_cat = {}
        for h in self.history:
            c = h["diag"]["error_category"]
            by_cat[c] = by_cat.get(c, 0) + 1
        return {
            "session": self.session_start, "total": total,
            "matched": matched, "unmatched": total - matched,
            "by_category": by_cat,
        }

    # ---------- 交互式：控制台里听取反馈 ----------
    def console_loop(self):
        print("调试建议插件已启动。环境：" + self.env.describe())
        print("请输入报错原文，输入 q 退出。")
        while True:
            text = input("\n>>> ").strip()
            if text.lower() in ("q", "quit", "exit"):
                print("已退出。本会话共处理", len(self.history), "条反馈。")
                return
            if not text:
                continue
            rec = self.handle_feedback(text)
            s = rec["suggestion"]
            print(f"\n[诊断] {rec['diag']['rule_id'] or '未匹配'} | "
                  f"{s['category']} | 风险:{s['risk']}")
            print(f"[建议] {s['summary']}")
            for i, step in enumerate(s["steps"], 1):
                print(f"  {i}. {step}")


if __name__ == "__main__":
    DebugPlugin().console_loop()
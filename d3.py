import re


# ===================== 20类高频报错规则库（完整标准化版本） =====================
# 所有匹配关键词均为报错原文固定片段，无自定义占位符，可直接正则匹配
ERROR_RULES = [
    # ---------- MVP核心覆盖（E001-E012）----------
    {
        "rule_id": "E001",
        "pattern": r"ModuleNotFoundError: No module named '([a-zA-Z0-9_\-]+)'",
        "error_type": "依赖缺失",
        "error_category": "依赖类",
        "risk_level": "高风险",
        "root_cause": "当前Python环境未安装对应的第三方依赖包"
    },
    {
        "rule_id": "E002",
        "pattern": r"不是内部或外部命令，也不是可运行的程序",
        "error_type": "命令未识别",
        "error_category": "环境变量类",
        "risk_level": "高风险",
        "root_cause": "Python或对应工具未加入系统PATH环境变量"
    },
    {
        "rule_id": "E003",
        "pattern": r"ImportError: cannot import name",
        "error_type": "依赖导入失败",
        "error_category": "依赖类",
        "risk_level": "高风险",
        "root_cause": "包版本不兼容、安装不完整或存在循环导入"
    },
    {
        "rule_id": "E004",
        "pattern": r"SyntaxError: invalid syntax",
        "error_type": "语法版本不兼容",
        "error_category": "版本类",
        "risk_level": "中风险",
        "root_cause": "代码使用了当前Python版本不支持的语法特性"
    },
    {
        "rule_id": "E005",
        "pattern": r"PermissionError: \[WinError 5\] 拒绝访问",
        "error_type": "权限不足",
        "error_category": "系统权限类",
        "risk_level": "中风险",
        "root_cause": "向系统目录写入或安装包时，缺少管理员权限"
    },
    {
        "rule_id": "E006",
        "pattern": r"UnicodeDecodeError",
        "error_type": "编码错误",
        "error_category": "路径编码类",
        "risk_level": "中风险",
        "root_cause": "中文路径/用户名导致GBK与UTF-8编码冲突"
    },
    {
        "rule_id": "E007",
        "pattern": r"DLL load failed: 找不到指定的模块",
        "error_type": "系统依赖缺失",
        "error_category": "系统依赖类",
        "risk_level": "高风险",
        "root_cause": "缺少VC++运行库，或包与系统架构不匹配"
    },
    {
        "rule_id": "E008",
        "pattern": r"FileNotFoundError",
        "error_type": "文件未找到",
        "error_category": "工作目录类",
        "risk_level": "中风险",
        "root_cause": "IDE运行工作目录与代码文件目录不一致"
    },
    {
        "rule_id": "E009",
        "pattern": r"无法加载文件.*因为在此系统上禁止运行脚本",
        "error_type": "脚本执行被阻止",
        "error_category": "系统策略类",
        "risk_level": "中风险",
        "root_cause": "PowerShell默认执行策略限制，虚拟环境激活失败"
    },
    {
        "rule_id": "E010",
        "pattern": r"VersionConflict",
        "error_type": "依赖版本冲突",
        "error_category": "依赖类",
        "risk_level": "中风险",
        "root_cause": "多个第三方库对同一依赖包的版本要求相互矛盾"
    },
    {
        "rule_id": "E011",
        "pattern": r"OSError: \[WinError 10048\] 通常每个套接字地址仅允许使用一次",
        "error_type": "端口占用",
        "error_category": "端口资源类",
        "risk_level": "低风险",
        "root_cause": "目标端口被其他程序占用，Web服务启动失败"
    },
    {
        "rule_id": "E012",
        "pattern": r"WARNING: You are using pip version",
        "error_type": "pip版本过低",
        "error_category": "工具版本类",
        "risk_level": "低风险",
        "root_cause": "pip工具版本过低，可能存在兼容性问题"
    },

    # ---------- 扩充预留（E013-E020，MVP阶段大模型兜底）----------
    {
        "rule_id": "E013",
        "pattern": r"ERROR: Could not find a version that satisfies the requirement",
        "error_type": "包安装失败-版本不匹配",
        "error_category": "网络源配置类",
        "risk_level": "中风险",
        "root_cause": "pip源不可用、包名错误或当前Python版本不支持该包"
    },
    {
        "rule_id": "E014",
        "pattern": r"ReadTimeoutError",
        "error_type": "包安装失败-下载超时",
        "error_category": "网络源配置类",
        "risk_level": "中风险",
        "root_cause": "网络不畅导致pip下载包超时，默认海外源连接不稳定"
    },
    {
        "rule_id": "E015",
        "pattern": r"RecursionError: maximum recursion depth exceeded",
        "error_type": "栈深度超限",
        "error_category": "环境资源类",
        "risk_level": "低风险",
        "root_cause": "递归深度超出Python默认限制，大数据处理场景易触发"
    },
    {
        "rule_id": "E016",
        "pattern": r"ssl\.SSLError: \[SSL: CERTIFICATE_VERIFY_FAILED\]",
        "error_type": "SSL证书验证失败",
        "error_category": "网络安全类",
        "risk_level": "中风险",
        "root_cause": "校园网/公司代理导致pip/conda下载时证书校验失败"
    },
    {
        "rule_id": "E017",
        "pattern": r"Failed to start embedded Python interpreter",
        "error_type": "IDE内嵌解释器启动失败",
        "error_category": "集成环境类",
        "risk_level": "中风险",
        "root_cause": "PyCharm等IDE内嵌解释器配置损坏或版本不兼容"
    },
    {
        "rule_id": "E018",
        "pattern": r"ImportError: DLL load failed while importing",
        "error_type": "指定包DLL加载失败",
        "error_category": "系统依赖类",
        "risk_level": "高风险",
        "root_cause": "特定第三方包的底层依赖库缺失，与系统架构不匹配"
    },
    {
        "rule_id": "E019",
        "pattern": r"error: Microsoft Visual C\+\+ 14\.0 or greater is required",
        "error_type": "编译环境缺失",
        "error_category": "编译环境类",
        "risk_level": "高风险",
        "root_cause": "安装含C扩展的包时，缺少VC++编译环境"
    },
    {
        "rule_id": "E020",
        "pattern": r"ValueError: source code string cannot contain null bytes",
        "error_type": "源码文件编码损坏",
        "error_category": "文件编码类",
        "risk_level": "中风险",
        "root_cause": "源码文件编码异常、存在空字节或文件损坏"
    }
]


# ===================== 报错解析核心函数（接口保持兼容） =====================
def parse_error(error_text: str) -> dict:
    """
    解析报错文本，输出结构化诊断结果
    :param error_text: 用户粘贴的完整报错原文
    :return: 结构化诊断结果字典
    """
    error_text = str(error_text).strip()
    # 空输入容错
    if not error_text:
        return {
            "is_matched": False,
            "rule_id": "",
            "error_type": "输入为空",
            "error_category": "其他",
            "risk_level": "待评估",
            "root_cause": "未输入报错信息",
            "match_entities": ()
        }

    # 按优先级遍历规则，匹配到即返回
    for rule in ERROR_RULES:
        match = re.search(rule["pattern"], error_text, re.IGNORECASE)
        if match:
            return {
                "is_matched": True,
                "rule_id": rule["rule_id"],
                "error_type": rule["error_type"],
                "error_category": rule["error_category"],
                "risk_level": rule["risk_level"],
                "root_cause": rule["root_cause"],
                "match_entities": match.groups()  # 提取包名等关键信息
            }

    # 无匹配规则，返回未知错误，后续走大模型兜底
    return {
        "is_matched": False,
        "rule_id": "",
        "error_type": "未知错误",
        "error_category": "其他",
        "risk_level": "待评估",
        "root_cause": "规则库未覆盖，需AI分析",
        "match_entities": ()
    }


# ===================== 全量自测验收（20条用例） =====================
if __name__ == "__main__":
    test_cases = [
        # E001-E012 核心用例
        "ModuleNotFoundError: No module named 'numpy'",
        "'python' 不是内部或外部命令，也不是可运行的程序",
        "ImportError: cannot import name 'pad_sequences' from 'keras.preprocessing.sequence'",
        "SyntaxError: invalid syntax",
        "PermissionError: [WinError 5] 拒绝访问",
        "UnicodeDecodeError: 'gbk' codec can't decode byte 0x80 in position 2",
        "DLL load failed: 找不到指定的模块",
        "FileNotFoundError: [Errno 2] No such file or directory: 'data.csv'",
        "无法加载文件 C:\\venv\\Scripts\\activate.ps1，因为在此系统上禁止运行脚本",
        "VersionConflict: (numpy 1.24.3, requires numpy==1.21.0)",
        "OSError: [WinError 10048] 通常每个套接字地址仅允许使用一次",
        "WARNING: You are using pip version 21.2.4; however, version 24.0 is available.",
        # E013-E020 扩充用例
        "ERROR: Could not find a version that satisfies the requirement torch==1.12.0",
        "ReadTimeoutError: HTTPSConnectionPool(host='pypi.org', port=443): Read timed out.",
        "RecursionError: maximum recursion depth exceeded while calling a Python object",
        "ssl.SSLError: [SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed",
        "Failed to start embedded Python interpreter: invalid path",
        "ImportError: DLL load failed while importing _numpy: 找不到指定的模块",
        "error: Microsoft Visual C++ 14.0 or greater is required. Get it with \"Microsoft C++ Build Tools\"",
        "ValueError: source code string cannot contain null bytes"
    ]

    print("===== 20类报错规则匹配测试 =====")
    success_count = 0
    for i, case in enumerate(test_cases, 1):
        result = parse_error(case)
        status = "✅" if result["is_matched"] else "❌"
        if result["is_matched"]:
            success_count += 1
        print(f"\n[{status}] 用例{i}（{result['rule_id']}）: {result['error_type']}")
        print(f"    风险等级：{result['risk_level']} | 根因：{result['root_cause']}")
        if result["match_entities"]:
            print(f"    提取实体：{result['match_entities']}")

    print(f"\n===== 测试完成：共20条，匹配成功{success_count}条 =====")
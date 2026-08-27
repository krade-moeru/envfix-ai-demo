# -*- coding: utf-8 -*-
"""streamlit run debug_plugin_demo.py"""
import streamlit as st
from debug_plugin import DebugPlugin

st.set_page_config(page_title="报错调试建议插件", layout="wide")
st.title("报错调试建议插件（规则库 20 类 + 环境信息增强）")

if "plugin" not in st.session_state:
    st.session_state.plugin = DebugPlugin()

plugin = st.session_state.plugin

with st.expander("查看当前软件/环境信息（插件自动查找）", expanded=False):
    st.json({
        "os": f"{plugin.env.os_name} {plugin.env.os_version} ({plugin.env.arch})",
        "python": plugin.env.python_version,
        "is_venv": plugin.env.is_venv,
        "packages": plugin.env.list_packages(),
    })

st.text_area("请粘贴报错原文（反馈）", key="err", height=150)
if st.button("生成调试建议"):
    if st.session_state.err.strip():
        rec = plugin.handle_feedback(st.session_state.err)
        s = rec["suggestion"]
        st.success(f"识别：{rec['diag']['rule_id'] or '未匹配'} | {s['category']} | 风险 {s['risk']}")
        st.markdown(f"**{s['summary']}**")
        st.markdown("**建议步骤：**")
        for i, step in enumerate(s["steps"], 1):
            st.write(f"{i}. {step}")
    else:
        st.warning("请先粘贴报错内容")

if st.button("查看本次会话调试报告"):
    st.json(plugin.get_debug_report())
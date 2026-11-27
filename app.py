"""
Study Planner AI - Streamlit Web Application
An intelligent tool-calling academic planning assistant built with LangGraph, LangChain, and Streamlit.
"""

import sys
from pathlib import Path
import streamlit as st

# Ensure project root is in python path
current_dir = Path(__file__).resolve().parent
if str(current_dir) not in sys.path:
    sys.path.insert(0, str(current_dir))

from agent_core import (
    DEFAULT_STEP_LIMIT,
    SUPPORTED_MODELS,
    run_study_planner_agent,
)

# Page configuration
st.set_page_config(
    page_title="Study Planner AI",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Custom minimalist styling
st.markdown(
    """
    <style>
    .main-title {
        font-size: 2.2rem;
        font-weight: 700;
        color: #1e293b;
        margin-bottom: 0.2rem;
    }
    .sub-title {
        font-size: 1.05rem;
        color: #64748b;
        margin-bottom: 1.5rem;
    }
    .trace-card {
        background-color: #f8fafc;
        border: 1px solid #e2e8f0;
        border-radius: 8px;
        padding: 12px;
        margin-bottom: 10px;
    }
    .badge {
        display: inline-block;
        padding: 2px 8px;
        font-size: 0.75rem;
        font-weight: 600;
        border-radius: 4px;
        background-color: #e0e7ff;
        color: #3730a3;
    }
    .stAlert {
        border-radius: 8px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# Session state initialization
if "messages" not in st.session_state:
    st.session_state.messages = []

# ==========================================
# SIDEBAR CONFIGURATION
# ==========================================
with st.sidebar:
    st.title("🎓 Study Planner AI")
    st.caption("Kalvium 3.3 Tool-Calling Agent")

    st.subheader("🔑 Gemini API Settings")
    api_key = st.text_input(
        "Gemini API Key",
        type="password",
        placeholder="AIzaSy...",
        help="Enter your personal Google Gemini API key. It is kept only in session memory.",
    )

    with st.expander("ℹ️ How to get a free API key", expanded=False):
        st.markdown(
            """
            1. Visit [Google AI Studio](https://aistudio.google.com/app/apikey).
            2. Sign in with your Google account.
            3. Click **Create API Key** and copy the generated key.
            4. Paste it here to interact with the planner.
            """
        )

    model_choice = st.selectbox(
        "Gemini Model",
        options=SUPPORTED_MODELS,
        index=0,
        help="Recommended: gemini-2.5-flash for fast and reliable tool calling.",
    )

    step_limit_choice = st.slider(
        "Agent Step Limit",
        min_value=3,
        max_value=20,
        value=DEFAULT_STEP_LIMIT,
        help="Maximum tool-calling cycles allowed before halting. Standard: 15. For testing step limits, set to 3.",
    )

    st.divider()

    st.subheader("🛠️ Available Tools")
    st.markdown(
        """
        - 🔍 `get_upcoming_tasks`: Read & filter deadlines from CSV.
        - 🧮 `calculate_study_hours`: Calculate pending hours & daily workload.
        - 📝 `draft_study_plan`: Generate daily study schedules with Pomodoro breaks.
        """
    )

    st.divider()

    # Clear chat functionality
    if st.button("🧹 Clear Chat", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

    st.divider()
    st.markdown(
        """
        <div style='font-size: 0.8rem; color: #64748b;'>
        🔒 <b>Privacy Guarantee</b>:<br>
        Your API key is never saved to disk, logged, or shared. It remains exclusively in your active browser session memory.
        </div>
        """,
        unsafe_allow_html=True,
    )

# ==========================================
# MAIN INTERFACE
# ==========================================
st.markdown('<div class="main-title">Study Planner AI</div>', unsafe_allow_html=True)
st.markdown(
    '<div class="sub-title">Your intelligent academic planning assistant. Ask questions about your deadlines, study workload, or daily plans.</div>',
    unsafe_allow_html=True,
)

# API Key check banner
if not api_key:
    st.info("👈 **Welcome!** Please enter your **Google Gemini API Key** in the sidebar to activate the agent.")

    st.markdown("### 💡 Example questions you can ask:")
    col1, col2 = st.columns(2)
    with col1:
        st.markdown(
            """
            - *"What are my upcoming pending assignments?"*
            - *"How many study hours do I need if I have 7 preparation days?"*
            """
        )
    with col2:
        st.markdown(
            """
            - *"Can you draft a 4-day study plan with breaks for my pending subjects?"*
            - *"What are good strategies for managing exam stress and revision?"*
            """
        )

# Render conversation history
for msg in st.session_state.messages:
    role = msg.get("role")
    content = msg.get("content", "")
    steps = msg.get("steps", [])
    limit_exceeded = msg.get("limit_exceeded", False)

    with st.chat_message(role):
        st.markdown(content)

        # Show agent execution trace under assistant responses
        if role == "assistant":
            with st.expander("Agent Steps / Execution Trace", expanded=False):
                if limit_exceeded:
                    st.warning("⚠️ **Step Limit Reached**: The agent stopped because it exceeded the configured maximum step limit.")

                if steps:
                    st.markdown(f"**Total Tool Executions**: `{len(steps)}`")
                    execution_order = " ➔ ".join([f"`{s['tool']}`" for s in steps])
                    st.markdown(f"**Execution Flow**: {execution_order}")
                    st.divider()

                    for step in steps:
                        st.markdown(
                            f"<div class='trace-card'>"
                            f"<b>Step {step['step']}</b> &nbsp; <span class='badge'>{step['tool']}</span> &nbsp; "
                            f"<small style='color: #64748b;'>({step.get('timestamp', '')})</small><br>"
                            f"<b>Tool Input:</b>"
                            f"</div>",
                            unsafe_allow_html=True,
                        )
                        st.json(step["input"])
                        st.markdown("<b>Tool Output:</b>", unsafe_allow_html=True)
                        st.code(step["output"], language="text")
                else:
                    st.info("Direct Response: No external tools were required for this query.")

# Chat input handling
user_input = st.chat_input("Ask a question about your academic schedule or study plans...")

if user_input:
    if not api_key:
        st.error("⚠️ Please provide a Gemini API Key in the sidebar before asking a question.")
        st.stop()

    # Append user message
    st.session_state.messages.append({"role": "user", "content": user_input})
    with st.chat_message("user"):
        st.markdown(user_input)

    # Generate assistant response
    with st.chat_message("assistant"):
        with st.spinner("Analyzing academic tasks and planning..."):
            try:
                # Prepare conversation history for agent
                history = [
                    {"role": m["role"], "content": m["content"]}
                    for m in st.session_state.messages[:-1]
                ]

                # Run LangGraph Agent
                response_text, execution_steps, limit_exceeded = run_study_planner_agent(
                    user_message=user_input,
                    chat_history=history,
                    api_key=api_key.strip(),
                    model_name=model_choice,
                    step_limit=step_limit_choice,
                )

                st.markdown(response_text)

                # Render execution steps
                with st.expander("Agent Steps / Execution Trace", expanded=False):
                    if limit_exceeded:
                        st.warning("⚠️ **Step Limit Reached**: Halted tool execution due to step limit.")

                    if execution_steps:
                        st.markdown(f"**Total Tool Executions**: `{len(execution_steps)}`")
                        flow = " ➔ ".join([f"`{s['tool']}`" for s in execution_steps])
                        st.markdown(f"**Execution Flow**: {flow}")
                        st.divider()

                        for step in execution_steps:
                            st.markdown(
                                f"<div class='trace-card'>"
                                f"<b>Step {step['step']}</b> &nbsp; <span class='badge'>{step['tool']}</span> &nbsp; "
                                f"<small style='color: #64748b;'>({step.get('timestamp', '')})</small><br>"
                                f"<b>Tool Input:</b>"
                                f"</div>",
                                unsafe_allow_html=True,
                            )
                            st.json(step["input"])
                            st.markdown("<b>Tool Output:</b>", unsafe_allow_html=True)
                            st.code(step["output"], language="text")
                    else:
                        st.info("Direct Response: No external tools were required.")

                # Save assistant response to session state
                st.session_state.messages.append({
                    "role": "assistant",
                    "content": response_text,
                    "steps": execution_steps,
                    "limit_exceeded": limit_exceeded,
                })

            except Exception as e:
                err_msg = str(e)
                # Polite, secure error handling without leaking sensitive strings
                if "API_KEY_INVALID" in err_msg or "403" in err_msg or "unregistered" in err_msg.lower():
                    st.error("Authentication Error: The provided Gemini API key appears invalid or expired. Please check your key in Google AI Studio.")
                elif "RESOURCE_EXHAUSTED" in err_msg or "429" in err_msg:
                    st.error("Quota Exceeded: Gemini API rate limit or quota exceeded. Please wait a moment or try again later.")
                elif "not found" in err_msg.lower() and "model" in err_msg.lower():
                    st.error(f"Model Unavailable: The model '{model_choice}' is not available for this key. Please select another model in the sidebar.")
                else:
                    st.error(f"Agent Processing Error: {err_msg}")

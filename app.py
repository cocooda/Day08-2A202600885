from __future__ import annotations

import streamlit as st

from src.task10_generation import generate_with_citation


def init_session_state() -> None:
    if "history" not in st.session_state:
        st.session_state.history = []  # type: ignore[attr-defined]
    if "top_k" not in st.session_state:
        st.session_state.top_k = 5  # type: ignore[attr-defined]


def format_source(metadata: dict, score: float) -> str:
    source = metadata.get("source") or metadata.get("title") or "Unknown"
    title = metadata.get("title")
    year = metadata.get("year", "N/A")
    label = f"**{title}**" if title else f"**{source}**"
    return f"{label}  \n`{source}` · {year} · score {score:.3f}"


def build_query_with_context(query: str) -> str:
    prior_questions = [
        item["content"]
        for item in st.session_state.history
        if item.get("role") == "user"
    ]
    if not prior_questions:
        return query
    follow_up = "\n".join(f"- {question}" for question in prior_questions[-4:])
    return f"Câu hỏi hiện tại: {query}\n\nNgữ cảnh các câu hỏi trước:\n{follow_up}"


def render_message(message: dict) -> None:
    role = "user" if message.get("role") == "user" else "assistant"
    with st.chat_message(role):
        st.markdown(message.get("content", ""))
        if message.get("sources"):
            with st.expander("Nguồn tham khảo", expanded=False):
                for index, source in enumerate(message["sources"], start=1):
                    meta = source.get("metadata", {})
                    st.markdown(f"{index}. {format_source(meta, source.get('score', 0.0))}")


def render_latest_sources() -> None:
    if not st.session_state.history:
        return
    latest = st.session_state.history[-1]
    sources = latest.get("sources", [])
    if not sources:
        return

    st.divider()
    st.subheader("Tài liệu nguồn đã dùng")
    for index, source in enumerate(sources, start=1):
        meta = source.get("metadata", {})
        source_name = meta.get("source", "Không xác định")
        with st.expander(f"{index}. {source_name} ({meta.get('year', 'N/A')})"):
            st.markdown(f"**Nguồn:** {source_name}")
            st.markdown(f"**Loại tài liệu:** {meta.get('doc_type', 'N/A')}")
            if meta.get("title"):
                st.markdown(f"**Tiêu đề:** {meta['title']}")
            if meta.get("url"):
                st.markdown(f"**URL gốc:** {meta['url']}")
            st.markdown(f"**Điểm:** {source.get('score', 0.0):.4f}")
            st.markdown("**Nội dung trích dẫn:**")
            st.text_area(
                "Nội dung trích dẫn",
                value=source.get("content", ""),
                height=180,
                key=f"source_content_{index}",
                label_visibility="hidden",
            )


def main() -> None:
    st.set_page_config(page_title="RAG Law Chatbot", page_icon="💬", layout="wide")
    init_session_state()

    st.markdown(
        """
        <style>
        .block-container {max-width: 1080px; padding-top: 2rem;}
        [data-testid="stChatMessage"] {
            border: 1px solid #e5e7eb;
            border-radius: 8px;
            padding: 0.75rem;
            margin-bottom: 0.75rem;
        }
        [data-testid="stChatMessage"] p {line-height: 1.65;}
        </style>
        """,
        unsafe_allow_html=True,
    )

    st.title("RAG Chatbot pháp luật ma túy và tin tức liên quan")
    st.caption("Trả lời dựa trên retrieval pipeline, có citation và danh sách nguồn đã dùng.")

    with st.sidebar:
        st.header("Cài đặt nhanh")
        st.number_input(
            "Số nguồn truy xuất (top_k)",
            min_value=1,
            max_value=10,
            value=st.session_state.top_k,
            key="top_k",
            help="Số lượng chunk nguồn được lấy để tạo câu trả lời.",
        )
        st.divider()
        st.markdown("**Ghi chú:**")
        st.markdown("- Có `OPENAI_API_KEY`: dùng OpenAI để sinh câu trả lời.")
        st.markdown("- Không có API key: dùng fallback nội bộ, vẫn kèm citation.")
        st.markdown("- Follow-up được hỗ trợ bằng lịch sử câu hỏi trong phiên.")

    for message in st.session_state.history:
        render_message(message)

    query = st.chat_input("Ví dụ: nghệ sĩ liên quan ma túy")
    if query and query.strip():
        user_query = query.strip()
        retrieval_query = build_query_with_context(user_query)
        st.session_state.history.append({"role": "user", "content": user_query})
        with st.spinner("Đang truy xuất nguồn và sinh câu trả lời..."):
            result = generate_with_citation(retrieval_query, top_k=st.session_state.top_k)

        st.session_state.history.append(
            {
                "role": "assistant",
                "content": result.get("answer", "Xin lỗi, tôi không tìm được câu trả lời."),
                "sources": result.get("sources", []),
            }
        )
        st.rerun()

    render_latest_sources()
    st.divider()
    st.caption("Pipeline: Streamlit → Task 9 retrieval → Task 10 generation.")


if __name__ == "__main__":
    main()

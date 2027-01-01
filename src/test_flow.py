"""Tests for the R6 LangGraph contract-answer workflow."""

from src.flow import run_flow

class FakeRetriever:
    def __init__(self, passages=None, failure_reason=None):
        self.passages = passages or []
        self.failure_reason = failure_reason
        self.calls = []

    def retrieve_with_audit(
        self, query, k=4, include_partial=False, score_threshold=None
    ):
        self.calls.append(query)
        return {
            "query_masked": query,
            "passages": self.passages,
            "failure_reason": self.failure_reason,
            "candidate_files": ["doc_1234.txt"],
            "eligible_corpus": "primary",
            "config": {},
        }

PASSAGE = {
    "file": "doc_1234.txt",
    "text": "The supplier shall maintain accurate financial records.",
    "score": 0.9,
}

def test_flow_releases_verified_answer(monkeypatch):
    import src.flow as flow

    retriever = FakeRetriever(passages=[PASSAGE])
    model_calls = []

    def fake_logged_chat(purpose, chat_llm, messages):
        model_calls.append(messages)
        return (
            '{"route":"answer",'
            '"answer":"The supplier must maintain accurate records.",'
            '"citations":[{"file":"doc_1234.txt",'
            '"quote":"The supplier shall maintain accurate financial records"}]}'
        )

    monkeypatch.setattr(flow, "logged_chat", fake_logged_chat)
    monkeypatch.setattr(
        flow,
        "verify_citation",
        lambda citation, **kwargs: {"verified": True},
    )

    result = run_flow("Q1", "What records must be maintained?", retriever, object())

    assert result["route"] == "answer"
    assert result["attempts"] == 1
    assert result["verification_passed"] is True
    assert len(model_calls) == 1


def test_flow_masks_personal_question_before_retrieval_and_chat(monkeypatch):
    import src.flow as flow

    monkeypatch.setenv("CONTRACTS_PERSON_NAMES", "Ada Example")
    retriever = FakeRetriever(passages=[PASSAGE])
    prompts = []

    def fake_logged_chat(purpose, chat_llm, messages):
        prompts.extend(messages)
        return '{"route":"decline","answer":"Insufficient evidence.","citations":[]}'

    monkeypatch.setattr(flow, "logged_chat", fake_logged_chat)
    result = run_flow(
        "Q6", "Ada Example called 9876543210. What is required?", retriever, object()
    )

    assert retriever.calls == ["[PERSON] called [PHONE]. What is required?"]
    assert "Ada Example" not in str(prompts)
    assert "9876543210" not in str(prompts)
    assert result["route"] == "decline"

def test_flow_declines_when_quote_cannot_be_verified(monkeypatch):
    import src.flow as flow

    retriever = FakeRetriever(passages=[PASSAGE])
    model_calls = []

    def fake_logged_chat(purpose, chat_llm, messages):
        model_calls.append(messages)
        return (
            '{"route":"answer",'
            '"answer":"Unsupported answer.",'
            '"citations":[{"file":"doc_1234.txt",'
            '"quote":"This wording does not appear in the passage"}]}'
        )

    monkeypatch.setattr(flow, "logged_chat", fake_logged_chat)
    monkeypatch.setattr(
        flow,
        "verify_citation",
        lambda citation, **kwargs: {"verified": True},
    )

    result = run_flow(
        "Q2",
        "What does the contract say?",
        retriever,
        object(),
        max_retries=1,
    )

    assert result["route"] == "decline"
    assert result["failure_reason"] == "verification_failed"
    assert result["citations"] == []
    assert result["attempts"] == 2
    assert len(model_calls) == 2

def test_flow_declines_blocked_sensitive_input(monkeypatch):
    import src.flow as flow

    retriever = FakeRetriever(passages=[PASSAGE])
    model_calls = []

    monkeypatch.setattr(
        flow,
        "logged_chat",
        lambda *args, **kwargs: model_calls.append(args),
    )

    result = run_flow(
        "Q3",
        "My password=hunter2. What does the contract say?",
        retriever,
        object(),
    )

    assert result["route"] == "decline"
    assert result["failure_reason"] == "blocked_sensitive_data"
    assert retriever.calls == []
    assert model_calls == []

def test_flow_declines_when_retrieval_finds_no_passages():
    retriever = FakeRetriever(failure_reason="no_matching_passages")

    result = run_flow(
        "Q4",
        "What does the agreement require?",
        retriever,
        object(),
    )

    assert result["route"] == "decline"
    assert result["failure_reason"] == "no_matching_passages"
    assert result["citations"] == []


def test_flow_passes_router_file_filter_and_retry_feedback(monkeypatch):
    import src.flow as flow

    class RoutedFakeRetriever:
        def __init__(self):
            self.kwargs = None

        def retrieve_with_audit(self, query, **kwargs):
            self.kwargs = kwargs
            return {
                "query_masked": query,
                "passages": [PASSAGE],
                "failure_reason": None,
                "candidate_files": ["doc_1234.txt"],
                "eligible_corpus": ["primary"],
                "config": {},
            }

    class FakeRouter:
        def resolve(self, question, agreement_id=None):
            return {"candidate_files": ["doc_1234.txt"], "matched_by": "test", "agreement_id": agreement_id}

    prompts = []

    def fake_logged_chat(purpose, chat_llm, messages):
        prompts.append(messages[1]["content"])
        if len(prompts) == 1:
            return (
                '{"route":"answer","answer":"Too long.",'
                '"citations":[{"file":"doc_1234.txt","quote":"Unverified wording"}]}'
            )
        return (
            '{"route":"answer","answer":"Verified.",'
            '"citations":[{"file":"doc_1234.txt","quote":"The supplier shall maintain accurate financial records"}]}'
        )

    monkeypatch.setattr(flow, "logged_chat", fake_logged_chat)
    monkeypatch.setattr(flow, "verify_citation", lambda citation, **kwargs: {"verified": True})

    retriever = RoutedFakeRetriever()
    result = run_flow(
        "Q5",
        "What records must be maintained?",
        retriever,
        object(),
        router=FakeRouter(),
        max_retries=1,
    )

    assert retriever.kwargs["file_filter"] == ["doc_1234.txt"]
    assert retriever.kwargs["k"] == 8
    assert result["route"] == "answer"
    assert result["attempts"] == 2
    assert "Previous draft failed quote verification" in prompts[1]

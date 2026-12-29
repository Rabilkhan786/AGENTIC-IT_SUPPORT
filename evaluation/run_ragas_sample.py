"""Run a small Ragas quality sample without changing application behavior."""

from __future__ import annotations

from it_support.config.settings import get_config, get_settings
from langchain_groq import ChatGroq
from pydantic import SecretStr
from ragas import EvaluationDataset, evaluate
from ragas.llms import LangchainLLMWrapper
from ragas.metrics import Faithfulness


def main() -> None:
    """Evaluate two sanitized grounded-answer fixtures with Ragas."""
    config = get_config()
    llm_config = config["llm"]
    phase9_config = config["phase9"]
    settings = get_settings()
    dataset = EvaluationDataset.from_list(
        [
            {
                "user_input": "What should I do for VPN error 809?",
                "response": (
                    "Restart the VPN client and check the approved VPN guide "
                    "for error 809."
                ),
                "retrieved_contexts": [
                    "The approved VPN guide says to restart the VPN client for error 809."
                ],
            },
            {
                "user_input": "What should I do for a printer queue problem?",
                "response": "Use the printer queue guide to clear the stuck job.",
                "retrieved_contexts": [
                    "The printer queue guide explains how to clear a stuck job."
                ],
            },
        ]
    )
    llm = LangchainLLMWrapper(
        ChatGroq(
            model=llm_config["model"],
            api_key=SecretStr(settings.groq_api_key or ""),
            temperature=llm_config["temperature"],
            max_tokens=llm_config["max_tokens"],
            max_retries=phase9_config["max_retries"],
            timeout=float(phase9_config["max_elapsed_seconds"]),
        )
    )
    result = evaluate(
        dataset,
        metrics=[Faithfulness()],
        llm=llm,
        raise_exceptions=False,
        show_progress=False,
    )
    print(result.to_pandas()[["user_input", "faithfulness"]].to_dict("records"))


if __name__ == "__main__":
    main()

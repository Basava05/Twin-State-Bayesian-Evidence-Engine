# LangChain and LangGraph in the chat layer

The Bayesian engine still calculates ingredient-level probabilities and credible intervals. The existing chat service still retrieves evidence and determines the recommendation category before it calls this workflow. The graph only chooses how to explain that result.

1. **LangGraph** receives the existing evidence snapshot. If it is empty or the existing classification is insufficient data, it uses a deterministic explanation without calling the model for this step. Otherwise, it routes to generation.
2. **LangChain Core** formats the question and the evidence JSON with a prompt template, then calls the existing provider through a runnable. The model explains the evidence; it does not calculate probabilities or change the recommendation category.
3. An error or empty model response routes to the same deterministic explanation. It retains the available counts, intervals, and caveats. Chat storage and the API response shape stay the same.

This workflow is not an autonomous agent. It does not add a new model provider, graph persistence, or LangSmith tracing. The existing question extraction, food lookup, and red-flag paths remain outside it.

Run the offline workflow and Bayesian regression tests from the backend directory after installing its requirements:

    python -m pytest -q tests

The workflow tests use a fake provider and do not seed or connect to MongoDB.

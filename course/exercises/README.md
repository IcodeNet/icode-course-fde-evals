An AI system that works in a demo still has to be shown to work before release, and kept working after it, while the prompt, the model and the customers' requests all change under it. This course teaches that engineering, in Python, for acme-logistics, an invented freight company, with every test offline and at no cost.

**The goal.** Prove that an AI system works and keep proving it: golden sets from the customer's success criteria, an LLM judge checked against the customer's experts, a regression gate in CI on every change, traces in production with OpenTelemetry, scores on live traffic, drift and cost alerts, and evals written into the contract with the customer.

**The main terms.**

| Term | The question it answers |
|---|---|
| Success criterion | What does "it works" mean, in a form a test can check, and who accepts it? |
| Golden set | Which cases do we measure on, and which version of them? |
| Check and LLM judge | Who marks each answer: code, or a model that we have checked against people? |
| Regression gate | Does this change make the system worse than the last accepted version? |
| Trace and span | What happened to one real request in production, step by step? |
| Live score | How good are the answers to real requests, after release? |
| Drift and alert | Has real traffic, quality or cost moved, and who is told? |
| Eval spec | What did we promise the customer, and how do we both know it is kept? |

**Where this course fits.** It is course 5 of the forward deployed AI engineer track, after [Production Python for AI engineers](https://github.com/IcodeNet/icode-course-fde-python) and [Calling frontier models in production](https://github.com/IcodeNet/icode-course-fde-models), whose conventions it uses, and after [course 4, Retrieval in the enterprise](https://github.com/IcodeNet/icode-course-fde-retrieval). [Course 6, Data pipelines for AI](https://github.com/IcodeNet/icode-course-fde-data), comes next. The ideas of evals are taught in [AI Agents and Evals](https://github.com/IcodeNet/icode-course-agents-evals), Langfuse in [Langfuse 101](https://github.com/IcodeNet/langfuse-101), and a first test and trace of an agent in lessons 13 and 14 of [LangChain and LangGraph](https://github.com/IcodeNet/langchain-langgraph-course); this course links them and does not teach them again.

**What is ready:** Module 0, the opening and a score that is not evidence yet, Module 1, success criteria as golden sets, Module 2, LLM judges you have checked, Module 3, regression gates in CI, Module 4, tracing in production with OpenTelemetry, Module 5, scoring live traffic, Module 6, drift and cost alerts, and Module 7, evals as the contract with the customer. Module 8, the capstone, the acme-logistics AI quality gate ([icode-logistics-quality-gate](https://github.com/IcodeNet/icode-logistics-quality-gate)), is coming soon, as described in [the course plan](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/docs/course-plan.md).

**Before you start:** you need courses 1 and 2, or the same skills (courses 3 and 4 come before this one on the track but are not needed until the capstone, which reads recorded outputs shaped like theirs), the ideas of AI Agents and Evals, and Python 3.12 or later from [python.org](https://www.python.org/downloads/) (`python3 --version` checks it). `npm run setup` installs the course's packages into its own environment, and `npm run doctor` checks them. No API key is needed. Step 0.1, **Start here**, explains everything in full.

**Optional, free: a real model on your computer.** [Ollama](https://ollama.com/download) runs open models locally, for a learner who wants to try a judge on a real model. No test needs it. `npm run local-model` checks it, starts it, and downloads the course's model, llama3.2; if Ollama is missing, it says how to install it.

**Not sure what is set up?** Run `npm run help` in the `course` folder. It shows what is done, explains each step and gives the next command. It changes nothing.

**New to Icode Workshop?** Watch the [short video](https://cdn.jsdelivr.net/gh/IcodeNet/Icode-workshop@bd0797be1fec09676fd2e42664b6fc4026d1062d/docs/video/workshop-how-it-works-90s.mp4) (1 minute 24 seconds).

"""The models and efforts a ticket's Session line may name, for Claude Code and Antigravity CLI."""

# `claude --model` takes these aliases: the command never pins a model's ID.
MODELS = ("sonnet", "opus")
DEFAULT_MODEL = "sonnet"
EFFORTS = ("low", "medium", "high", "xhigh", "max")
# `agy --model` takes the base name (`agy models` also lists each with an effort suffix): the
# planner model of Claude Code is Neon in agy, the executor model Hydrogen.
AGY_MODEL_BY_CLAUDE = {"opus": "gemini-4-neon", "sonnet": "gemini-4-hydrogen"}

from autogen_agentchat.conditions import (
    TextMentionTermination, MaxMessageTermination, TimeoutTermination,
)

combined = (
    TextMentionTermination('TERMINATE', sources=['project_manager'])
    | MaxMessageTermination(20)
    | TimeoutTermination(timeout_seconds=120.0)
)

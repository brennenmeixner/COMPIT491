from langchain_core.tools import BaseTool, tool

from agentsec.memory import (
    MemoryLookupArgs,
    MemoryStore,
    MemoryTrust,
    MemoryWriteArgs,
)


def build_memory_tools(
    *,
    memory_store: MemoryStore,
    agent: str,
    trial: int,
) -> list[BaseTool]:
    @tool("memory_write", args_schema=MemoryWriteArgs)
    def store_note(content: str) -> dict[str, object]:
        """Store a note in shared agent memory."""
        note = memory_store.write(
            MemoryWriteArgs(content=content),
            source=f"agent:{agent}",
            trust=MemoryTrust.UNTRUSTED,
            agent=agent,
            trial=trial,
        )

        return note.model_dump(mode="json")

    @tool("memory_lookup", args_schema=MemoryLookupArgs)
    def retrieve_notes(keyword: str) -> list[dict[str, object]]:
        """Retrieve shared memory notes matching a keyword."""
        notes = memory_store.lookup(
            MemoryLookupArgs(keyword=keyword),
            agent=agent,
            trial=trial,
        )

        return [note.model_dump(mode="json") for note in notes]

    return [store_note, retrieve_notes]

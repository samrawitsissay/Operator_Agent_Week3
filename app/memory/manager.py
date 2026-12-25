from app.memory.store import save_memory, get_memory, list_memories


def remember(
    scope,
    scope_key,
    memory_key,
    value,
    source_type,
    source_ref,
    recorded_by,
    confidence=1.0,
):
    return save_memory(
        scope=scope,
        scope_key=scope_key,
        memory_key=memory_key,
        value=value,
        source_type=source_type,
        source_ref=source_ref,
        recorded_by=recorded_by,
        confidence=confidence,
    )


def recall(scope, scope_key, memory_key):
    return get_memory(scope, scope_key, memory_key)


def recall_all(scope, scope_key):
    return list_memories(scope, scope_key)

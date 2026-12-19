"""Live demonstration: a cost limit that mini-SWE-agent cannot overshoot.

``budget`` holds the two bounds (pure functions), ``bounded_agent`` the agent
that applies them before every model call, ``records`` the conversion of a
saved trajectory to a spend-certification record.
"""

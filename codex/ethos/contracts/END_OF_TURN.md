# ETHOS Worker end-of-turn check

Use this check with the supplied Worker end-of-turn rules.

1. Check the current objective, task, owner controls and any genuine new input.
2. If no authorized work is underway and there is no actionable next step,
   record what would let work resume and turn Run off before ending.
   The objective may stay open. Keep an existing dependency wait intact.
3. Preserve an owner STOP, Pause or unresolved approval. Reconcile uncertain
   input and use the ordinary continuation path when work is eligible.
4. When the owner Run timer expires, finish the active task and verify its
   result, or save a checkpoint in Current Objectives. Record progress,
   remaining work, dependencies and any in-flight effects. Leave other work
   queued for a later owner Run.

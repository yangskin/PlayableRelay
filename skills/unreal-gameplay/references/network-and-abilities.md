# Networked play and abilities

## Follow a request from input to all observers

1. Record the net mode, authority, owning connection, local control, current pawn and intended audience. A locally controlled pawn can be a client proxy. Actor ownership governs RPC routing. Authority governs the final gameplay decision.
2. Send client intent through an existing owned, replicated endpoint such as the player's controller or possessed pawn. A shared pickup usually has no owning client. Avoid transferring ownership just to send a request. Derive the caller from the connection. Check target identity, relevancy to the action, range, team, permissions, resources, cooldown and request freshness on the server as appropriate.
3. Commit once on authority. Where application retries can duplicate a cost or grant, scope the request ID to the requester and operation lifetime. Keep the original result for the retry window. A different payload with the same ID is a conflict. Invalidate stale callbacks on cancellation, round change or avatar replacement.
4. Replicate the state needed by each audience. For a new replicated field verify the actor and component replication settings, property specifier, lifetime registration, conditions, relevancy and dormancy. Prefer a single snapshot for fields consumed together. Handle unresolved object references. Never require an order across different RepNotify callbacks or actors. Replication can skip intermediate values.
5. Refresh clients from the current snapshot on attachment and on change. In native C++ call the shared update path explicitly for authority-side observers when needed. Reserve transient effects for observers present at the time. A multicast alone cannot restore durable state for late joiners. For countdowns, replicate an authoritative deadline and compare against the synchronized server clock.
6. Test the server, owning client and another client. Include a denied request, simultaneous attempts, late join, possession change and a delayed update as relevant. Check dedicated-server behavior when supported. Record prediction correction, actual committed costs and the last observable value per role.

## Choose the project's ability path

For a simple local interaction, use a command on the existing actor or component. Check existing ability systems before introducing GAS. GAS is useful when the design calls for coordinated activation rules, effects, attributes, costs, cooldowns, tags or prediction. Changing frameworks is a separate architectural decision.

When GAS is in use, trace one working ability from input or gameplay event to its end before adding another.

- Locate the Ability System Component (ASC), its owner and its avatar. An ASC on PlayerState can outlive a pawn. Initialize or refresh actor info on the relevant server and client paths when the owner and avatar are ready. Inspect possession and replicated PlayerState readiness. Detach the old avatar and clear avatar-scoped bindings, tasks and effects without removing persistent progression.
- Check the actual ability spec, grant source, level, input route, instancing policy, execution policy, required and blocked tags, costs, cooldowns and target rules. Grant and remove abilities on authority. Track grant handles so respawning does not multiply grants. Keep activation-local state off shared class defaults.
- Check tag registration and intended exact or hierarchical matches. Inspect authored effect classes, attribute sets, magnitudes, duration, stacking and removal policy. Keep tunable definitions shared and immutable at runtime. Put per-use values on the spec or activation instance.
- Use the ASC's activation path, such as `TryActivateAbility`. A preview query does not reserve resources. Recheck the target at the commitment point. Handle `CommitAbility` failure, settle costs and cooldowns once, and follow the existing prediction policy. Keep irreversible rewards authoritative. Avoid applying a predicted effect a second time on confirmation.
- Identify what ends the activation on success, rejection, interruption, timeout, death and avatar replacement. Use the engine's end or cancellation path, including `EndAbility` for an ability ending itself. Release custom listeners, timers and temporary state exactly once. Confirm a subsequent activation is possible.

For a failed ability, record the first difference from the working path. Check granted spec, input event, owner/avatar readiness, activation failure tags, resource delta, target validity, active effect handles and completion. Test insufficient resources, cancellation before and after commitment, cooldown expiry and respawn. Keep diagnostic data scoped to the test.

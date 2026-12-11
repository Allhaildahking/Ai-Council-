-- AI Council Neon Managed Better Auth application schema.
-- Apply once to the ai_council database after provisioning Neon Auth and Data API.

CREATE TABLE public.github_connections (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES neon_auth."user"(id) ON DELETE CASCADE,
  github_user_id BIGINT NOT NULL,
  github_login TEXT NOT NULL,
  encrypted_access_token BYTEA NOT NULL,
  token_nonce BYTEA NOT NULL,
  encryption_key_version SMALLINT NOT NULL DEFAULT 1,
  scopes TEXT[] NOT NULL DEFAULT '{}',
  token_type TEXT NOT NULL DEFAULT 'bearer',
  connected_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  last_used_at TIMESTAMPTZ,
  revoked_at TIMESTAMPTZ,
  UNIQUE (user_id, github_user_id)
);
CREATE INDEX github_connections_user_active_idx
  ON public.github_connections(user_id) WHERE revoked_at IS NULL;

CREATE TABLE public.github_oauth_states (
  state_hash BYTEA PRIMARY KEY,
  user_id UUID NOT NULL REFERENCES neon_auth."user"(id) ON DELETE CASCADE,
  code_verifier_ciphertext BYTEA NOT NULL,
  verifier_nonce BYTEA NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  expires_at TIMESTAMPTZ NOT NULL,
  consumed_at TIMESTAMPTZ
);
CREATE INDEX github_oauth_states_expiry_idx ON public.github_oauth_states(expires_at);

CREATE TABLE public.action_approvals (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES neon_auth."user"(id) ON DELETE CASCADE,
  action TEXT NOT NULL,
  tool_id TEXT NOT NULL,
  target TEXT NOT NULL,
  parameters JSONB NOT NULL DEFAULT '{}'::jsonb,
  request_hash TEXT NOT NULL,
  idempotency_key TEXT NOT NULL,
  estimated_cost TEXT NOT NULL DEFAULT 'unknown',
  status TEXT NOT NULL DEFAULT 'pending'
    CHECK (status IN ('pending','approved','rejected','expired','executing','succeeded','failed','cancelled')),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  expires_at TIMESTAMPTZ NOT NULL,
  decision_at TIMESTAMPTZ,
  executed_at TIMESTAMPTZ,
  result JSONB,
  failure_code TEXT,
  UNIQUE (user_id, idempotency_key)
);
CREATE INDEX action_approvals_user_created_idx
  ON public.action_approvals(user_id, created_at DESC);
CREATE INDEX action_approvals_pending_idx
  ON public.action_approvals(expires_at) WHERE status = 'pending';

CREATE TABLE public.integration_audit_log (
  id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  user_id UUID NOT NULL REFERENCES neon_auth."user"(id) ON DELETE CASCADE,
  integration TEXT NOT NULL,
  event_type TEXT NOT NULL,
  resource_ref TEXT,
  metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX integration_audit_user_created_idx
  ON public.integration_audit_log(user_id, created_at DESC);

ALTER TABLE public.github_connections ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.github_oauth_states ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.action_approvals ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.integration_audit_log ENABLE ROW LEVEL SECURITY;

CREATE POLICY github_connections_owner ON public.github_connections
  FOR ALL TO authenticated
  USING (user_id = (SELECT auth.user_id())::uuid)
  WITH CHECK (user_id = (SELECT auth.user_id())::uuid);
CREATE POLICY github_oauth_states_owner ON public.github_oauth_states
  FOR ALL TO authenticated
  USING (user_id = (SELECT auth.user_id())::uuid)
  WITH CHECK (user_id = (SELECT auth.user_id())::uuid);
CREATE POLICY action_approvals_owner ON public.action_approvals
  FOR ALL TO authenticated
  USING (user_id = (SELECT auth.user_id())::uuid)
  WITH CHECK (user_id = (SELECT auth.user_id())::uuid);
CREATE POLICY integration_audit_owner_select ON public.integration_audit_log
  FOR SELECT TO authenticated
  USING (user_id = (SELECT auth.user_id())::uuid);
CREATE POLICY integration_audit_owner_insert ON public.integration_audit_log
  FOR INSERT TO authenticated
  WITH CHECK (user_id = (SELECT auth.user_id())::uuid);

GRANT USAGE ON SCHEMA public TO authenticated;
GRANT SELECT ON public.github_connections TO authenticated;
GRANT SELECT, INSERT ON public.action_approvals TO authenticated;
GRANT SELECT ON public.integration_audit_log TO authenticated;

CREATE OR REPLACE FUNCTION public.current_user_id()
RETURNS uuid
LANGUAGE sql STABLE SECURITY INVOKER
SET search_path = ''
AS $$ SELECT auth.user_id()::uuid $$;
GRANT EXECUTE ON FUNCTION public.current_user_id() TO authenticated;

CREATE OR REPLACE FUNCTION public.force_pending_approval()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = ''
AS $$
BEGIN
  NEW.user_id := auth.user_id()::uuid;
  NEW.status := 'pending';
  NEW.created_at := now();
  NEW.expires_at := now() + interval '15 minutes';
  NEW.decision_at := NULL;
  NEW.executed_at := NULL;
  NEW.result := NULL;
  NEW.failure_code := NULL;
  RETURN NEW;
END;
$$;
CREATE TRIGGER action_approvals_force_pending
  BEFORE INSERT ON public.action_approvals
  FOR EACH ROW EXECUTE FUNCTION public.force_pending_approval();

CREATE OR REPLACE FUNCTION public.decide_action_approval(
  p_approval_id uuid,
  p_decision text
)
RETURNS SETOF public.action_approvals
LANGUAGE plpgsql SECURITY DEFINER
SET search_path = ''
AS $$
BEGIN
  IF p_decision NOT IN ('approved', 'rejected') THEN
    RAISE EXCEPTION 'Decision must be approved or rejected';
  END IF;
  RETURN QUERY
    UPDATE public.action_approvals
    SET status = p_decision, decision_at = now()
    WHERE id = p_approval_id
      AND user_id = auth.user_id()::uuid
      AND status = 'pending'
      AND expires_at > now()
    RETURNING *;
END;
$$;
REVOKE ALL ON FUNCTION public.decide_action_approval(uuid, text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.decide_action_approval(uuid, text) TO authenticated;
REVOKE ALL ON FUNCTION public.force_pending_approval() FROM PUBLIC;

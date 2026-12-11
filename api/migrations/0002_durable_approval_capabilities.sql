-- Durable, capability-protected approvals.
-- Additive migration: existing approval rows remain owned by their user.
ALTER TABLE public.action_approvals
  ADD COLUMN IF NOT EXISTS capability_token_hash TEXT;

-- Existing approvals are not trusted as valid capabilities. They cannot be
-- looked up or decided after this migration unless re-created.
UPDATE public.action_approvals
SET capability_token_hash = ''
WHERE capability_token_hash IS NULL;

ALTER TABLE public.action_approvals
  ALTER COLUMN capability_token_hash SET NOT NULL,
  ALTER COLUMN capability_token_hash DROP DEFAULT;

DROP FUNCTION IF EXISTS public.decide_action_approval(uuid, text);

CREATE OR REPLACE FUNCTION public.decide_action_approval(
  p_approval_id uuid,
  p_decision text,
  p_token_hash text
)
RETURNS SETOF public.action_approvals
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
BEGIN
  IF p_decision NOT IN ('approved', 'rejected') THEN
    RAISE EXCEPTION 'Decision must be approved or rejected';
  END IF;
  IF p_token_hash IS NULL OR length(p_token_hash) <> 64 THEN
    RAISE EXCEPTION 'Invalid approval capability';
  END IF;

  RETURN QUERY
    UPDATE public.action_approvals
    SET status = p_decision, decision_at = now()
    WHERE id = p_approval_id
      AND user_id = auth.user_id()::uuid
      AND capability_token_hash = p_token_hash
      AND status = 'pending'
      AND expires_at > now()
    RETURNING *;
END;
$$;

REVOKE ALL ON FUNCTION public.decide_action_approval(uuid, text, text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.decide_action_approval(uuid, text, text) TO authenticated;

-- The legacy signature must remain unavailable.
REVOKE ALL ON FUNCTION public.force_pending_approval() FROM PUBLIC;

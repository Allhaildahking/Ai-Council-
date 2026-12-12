-- Durable, owner-scoped Council conversation sessions.
CREATE TABLE IF NOT EXISTS public.council_sessions (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES neon_auth."user"(id) ON DELETE CASCADE,
  title TEXT NOT NULL DEFAULT 'New session'
    CHECK (char_length(title) BETWEEN 1 AND 120),
  mode TEXT NOT NULL DEFAULT 'open_council'
    CHECK (mode IN ('debate','open_council','research','expert','decision','autonomous','trading_council')),
  rounds SMALLINT NOT NULL DEFAULT 1 CHECK (rounds BETWEEN 1 AND 5),
  status TEXT NOT NULL DEFAULT 'active'
    CHECK (status IN ('active','completed','interrupted')),
  transcript JSONB NOT NULL DEFAULT '[]'::jsonb
    CHECK (jsonb_typeof(transcript) = 'array' AND octet_length(transcript::text) <= 262144),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  last_active_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS council_sessions_owner_updated_idx
  ON public.council_sessions(user_id, updated_at DESC);
CREATE INDEX IF NOT EXISTS council_sessions_owner_active_idx
  ON public.council_sessions(user_id, last_active_at DESC)
  WHERE status = 'active';

ALTER TABLE public.council_sessions ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS council_sessions_owner ON public.council_sessions;
CREATE POLICY council_sessions_owner ON public.council_sessions
  FOR ALL TO authenticated
  USING (user_id = (SELECT auth.user_id())::uuid)
  WITH CHECK (user_id = (SELECT auth.user_id())::uuid);

GRANT SELECT, INSERT, UPDATE, DELETE ON public.council_sessions TO authenticated;

CREATE OR REPLACE FUNCTION public.set_council_session_metadata()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = ''
AS $$
BEGIN
  IF TG_OP = 'INSERT' THEN
    NEW.user_id := auth.user_id()::uuid;
    NEW.created_at := now();
  ELSE
    NEW.id := OLD.id;
    NEW.user_id := OLD.user_id;
    NEW.created_at := OLD.created_at;
  END IF;
  NEW.updated_at := now();
  NEW.last_active_at := now();
  RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS council_sessions_metadata ON public.council_sessions;
CREATE TRIGGER council_sessions_metadata
  BEFORE INSERT OR UPDATE ON public.council_sessions
  FOR EACH ROW EXECUTE FUNCTION public.set_council_session_metadata();

REVOKE ALL ON FUNCTION public.set_council_session_metadata() FROM PUBLIC;

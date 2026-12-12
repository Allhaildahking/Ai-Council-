-- Optimistic concurrency for cross-device Council session edits.
ALTER TABLE public.council_sessions
  ADD COLUMN IF NOT EXISTS version INTEGER NOT NULL DEFAULT 1 CHECK (version >= 1);

CREATE OR REPLACE FUNCTION public.set_council_session_metadata()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = ''
AS $$
BEGIN
  IF TG_OP = 'INSERT' THEN
    NEW.user_id := auth.user_id()::uuid;
    NEW.created_at := now();
    NEW.version := 1;
  ELSE
    NEW.id := OLD.id;
    NEW.user_id := OLD.user_id;
    NEW.created_at := OLD.created_at;
    NEW.version := OLD.version + 1;
  END IF;
  NEW.updated_at := now();
  NEW.last_active_at := now();
  RETURN NEW;
END;
$$;

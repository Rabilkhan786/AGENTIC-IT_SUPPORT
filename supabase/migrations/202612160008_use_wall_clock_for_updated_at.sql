-- Phase 3 review: transaction-stable now() hides writes in updated_at.

create or replace function public.set_updated_at()
returns trigger
language plpgsql
set search_path = public
as $$
begin
    new.updated_at = clock_timestamp();
    return new;
end;
$$;

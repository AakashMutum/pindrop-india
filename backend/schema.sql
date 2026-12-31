create schema pindrop;
revoke all on schema pindrop from public, anon, authenticated;
grant usage on schema pindrop to service_role;

create table pindrop.cards (
  n int primary key,
  photo text unique not null check (photo ~ '^[0-9]+$'),
  author text not null,
  region text not null,
  city text not null,
  actual float8[] not null,
  prediction float8[] not null
);
create table pindrop.matches (
  token uuid primary key default gen_random_uuid(),
  expires timestamptz not null default now() + interval '2 hours',
  cards int[] not null,
  answers jsonb not null default '[]',
  player int not null default 0,
  model int not null default 0
);
create index on pindrop.matches(expires);
alter table pindrop.cards enable row level security;
alter table pindrop.matches enable row level security;
grant select on pindrop.cards to service_role;
grant select,insert,update,delete on pindrop.matches to service_role;

create function pindrop.km(a float8[], b float8[]) returns float8
language sql immutable strict set search_path='' as $$
  select 12742*asin(sqrt(least(1,
    sin(radians(a[1]-b[1])/2)^2 +
    cos(radians(a[1]))*cos(radians(b[1]))*sin(radians(a[2]-b[2])/2)^2)))
$$;

create function public.pindrop_play(action text, session_id uuid default null,
  turn int default null, pin float8[] default null)
returns jsonb language plpgsql security invoker set search_path='' as $$
declare
  m pindrop.matches;
  c pindrop.cards;
  picks int[] := '{}';
  authors text[] := '{}';
  regions text[] := '{}';
  result jsonb;
  d float8;
  ai float8;
begin
  if action='start' then
    delete from pindrop.matches where expires <= now();
    for i in 1..200 loop
      select * into c from pindrop.cards where n=(select floor(random()*8212)::int);
      if found and not c.author=any(authors) and not c.region=any(regions) then
        picks:=array_append(picks,c.n);
        authors:=array_append(authors,c.author);
        regions:=array_append(regions,c.region);
        exit when cardinality(picks)=5;
      end if;
    end loop;
    if cardinality(picks)<>5 then raise exception 'Deck unavailable'; end if;
    insert into pindrop.matches(cards) values(picks) returning * into m;
    return jsonb_build_object('token',m.token,'authors',authors);
  end if;
  select * into m from pindrop.matches where token=session_id and expires>now() for update;
  if not found or turn is null or turn not between 0 and 4 or turn>jsonb_array_length(m.answers) then
    return null;
  end if;
  select * into strict c from pindrop.cards where n=m.cards[turn+1];
  if action='photo' then return to_jsonb(c.photo); end if;
  if action<>'guess' or action is null or pin is null or cardinality(pin)<>2 or
     pin[1] is null or pin[2] is null or pin[1] not between -90 and 90 or pin[2] not between -180 and 180 then
    return null;
  end if;
  if turn<jsonb_array_length(m.answers) then return m.answers->turn; end if;
  d:=pindrop.km(pin,c.actual);
  ai:=pindrop.km(c.prediction,c.actual);
  m.player:=m.player+(d<ai)::int;
  m.model:=m.model+(ai<d)::int;
  result:=jsonb_build_object('id',c.photo,'city',c.city,'state',c.region,'actual',c.actual,
    'guess',c.prediction,'pin',pin,'player',d,'model',ai,'score',array[m.player,m.model]);
  update pindrop.matches set answers=m.answers||jsonb_build_array(result),
    player=m.player,model=m.model where token=m.token;
  return result;
end
$$;
revoke execute on function public.pindrop_play from public, anon, authenticated;
grant execute on function public.pindrop_play to service_role;

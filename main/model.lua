-- Pepper Plank: pure game model. No GUI, no Defold APIs - the GUI
-- and the autoplay bot both drive through this module.
--
-- A Basque family queues on a rooftop to cross a gap to the house
-- door, carrying strings of red peppers, before a storm arrives.
-- You lay ONE of 3 planks for the member at the front of the queue.
-- Every crossing wears the plank down by that member's weight. If a
-- plank's remaining strength is less than the member's weight it
-- breaks mid-crossing: the member drops safely onto a striped awning
-- below, climbs back to the end of the queue, and that plank is gone.
-- Tap any queued member to bring them to the front (heavy members
-- first while planks are strong, light members later on worn planks).
-- A big ceiling fan under the pergola blows the storm back (+8
-- seconds) but wears out: limited uses per level, shown as fan pips.
--
-- Win: everyone across before the storm timer ends. Lose: the timer
-- expires, or all planks are broken with members still queued.
-- Score: +100 per member across, +50 per pepper string delivered,
-- time bonus (seconds left x 2), +150 no-break bonus. Stars from the
-- Python mirror thresholds in levels.lua. Missions rotate nobreak /
-- peppers / time15 / fan1.
--
-- The bot (mirrored in tools/gen_levels.py - keep them in sync):
-- bring the heaviest queued member to the front, lay the plank with
-- the smallest sufficient remaining strength (best fit), SEND; use
-- the fan only if the timer is under 12s and uses remain.
local levels = require("main.levels")

local M = {}

M.BOT_STEP = 0.15 -- seconds of wall time between bot actions
M.CROSS_DUR = 0.95 -- seconds for one crossing animation
M.FAN_BONUS = levels.FAN_BONUS or 8

function M.weight_of(member)
  return (levels.KIND_WEIGHT[member.kind] or 1)
    + (member.pepper and 1 or 0)
end

function M.score_for(s)
  local sc = (s.crossed or 0) * 100 + (s.peppers or 0) * 50
  if s.won then
    sc = sc + math.floor(math.max(0, s.time_left or 0)) * 2
    if (s.breaks or 0) == 0 then sc = sc + 150 end
  end
  return sc
end

function M.stars_for(s)
  local st = s.def.stars or {}
  local sc = M.score_for(s)
  if sc >= (st.s3 or 1e9) then return 3 end
  if sc >= (st.s2 or 1e9) then return 2 end
  return 1
end

local function mission_met(s)
  local m = s.def.mission
  if not m then return true end
  if m.type == "nobreak" then return (s.breaks or 0) == 0 end
  if m.type == "peppers" then
    return (s.peppers or 0) >= (s.total_peppers or 0)
  end
  if m.type == "time15" then return (s.time_left or 0) >= 15 end
  if m.type == "fan1" then return (s.fan_used or 0) <= 1 end
  return true
end

function M.new(def, wave)
  local queue = {}
  local total_peppers = 0
  for i, m in ipairs(def.members) do
    queue[i] = { kind = m.kind, pepper = m.pepper or false }
    if m.pepper then total_peppers = total_peppers + 1 end
  end
  local planks = {}
  for i = 1, 3 do
    planks[i] = { strength = def.planks[i] or 0,
                  start = def.planks[i] or 0 }
  end
  local s = {
    def = def,
    endless = def.endless or false,
    wave = wave or 0,
    queue = queue,
    total = #queue,
    total_peppers = total_peppers,
    planks = planks,
    sel_plank = 1,
    crossing = nil, -- { member, plank, will_break, t, dur }
    crossed = 0,
    crossed_list = {},
    peppers = 0,
    breaks = 0,
    refused = 0,
    fan_left = def.fan or 0,
    fan_used = 0,
    fan_bonus = 0,
    t = 0,
    last_elapsed = 0,
    bot_acc = 0,
    time_left = def.timer or 60,
    elapsed = 0,
    over = false,
    won = false,
    reason = nil,
    mission_ok = false,
    stars = 0,
    score = 0,
    events = {},
  }
  return s
end

-- Bring queued member i to the front of the queue.
function M.bring_to_front(s, i)
  if s.over or s.crossing then return false, "busy" end
  if not s.queue[i] then return false, "no_member" end
  if i == 1 then return true end
  local m = table.remove(s.queue, i)
  table.insert(s.queue, 1, m)
  s.events[#s.events + 1] = "reorder"
  return true
end

-- Select which plank is laid across the gap.
function M.select_plank(s, i)
  if s.over or s.crossing then return false, "busy" end
  if not s.planks[i] then return false, "no_plank" end
  if s.planks[i].strength <= 0 then
    s.refused = s.refused + 1
    s.events[#s.events + 1] = "plank_gone"
    return false, "plank_gone"
  end
  s.sel_plank = i
  s.events[#s.events + 1] = "select"
  return true
end

-- SEND the front member across the selected plank. The crossing
-- resolves in M.update after M.CROSS_DUR of wall time.
function M.send(s)
  if s.over or s.crossing then return false, "busy" end
  local member = s.queue[1]
  if not member then return false, "empty" end
  local plank = s.planks[s.sel_plank]
  if not plank or plank.strength <= 0 then
    s.refused = s.refused + 1
    s.events[#s.events + 1] = "plank_gone"
    return false, "plank_gone"
  end
  table.remove(s.queue, 1)
  s.crossing = {
    member = member,
    plank = s.sel_plank,
    will_break = plank.strength < M.weight_of(member),
    t = 0,
    dur = M.CROSS_DUR,
  }
  s.events[#s.events + 1] = "send"
  return true
end

-- Tap the ceiling fan: blow the storm back +8s. The fan wears out.
function M.use_fan(s)
  if s.over then return false, "over" end
  if (s.fan_left or 0) <= 0 then
    s.refused = s.refused + 1
    s.events[#s.events + 1] = "fan_dead"
    return false, "fan_dead"
  end
  s.fan_left = s.fan_left - 1
  s.fan_used = s.fan_used + 1
  s.fan_bonus = s.fan_bonus + M.FAN_BONUS
  s.time_left = (s.time_left or 0) + M.FAN_BONUS
  s.events[#s.events + 1] = "fan"
  return true
end

local function finish(s, won, reason)
  s.over = true
  s.won = won
  s.reason = reason
  s.mission_ok = won and mission_met(s) or false
  s.score = M.score_for(s)
  s.stars = won and M.stars_for(s) or 0
  s.events[#s.events + 1] = won and "win" or "lose"
end

local function resolve_crossing(s)
  local c = s.crossing
  s.crossing = nil
  local plank = s.planks[c.plank]
  local w = M.weight_of(c.member)
  if c.will_break then
    plank.strength = 0
    s.breaks = s.breaks + 1
    -- Drops safely onto the awning, climbs back to the queue end.
    s.queue[#s.queue + 1] = c.member
    s.events[#s.events + 1] = "break"
    -- If the selected plank just broke, lay the next living plank.
    if s.sel_plank == c.plank then
      for i = 1, 3 do
        if s.planks[i].strength > 0 then s.sel_plank = i break end
      end
    end
    local any = false
    for i = 1, 3 do
      if s.planks[i].strength > 0 then any = true end
    end
    if not any and #s.queue > 0 then
      finish(s, false,
        "All three planks are broken and the family is still queued.")
    end
  else
    plank.strength = plank.strength - w
    s.crossed = s.crossed + 1
    s.crossed_list[#s.crossed_list + 1] = c.member
    if c.member.pepper then
      s.peppers = s.peppers + 1
      s.events[#s.events + 1] = "pepper"
    end
    s.events[#s.events + 1] = "crossed"
    if #s.queue == 0 then
      finish(s, true, nil)
    end
  end
end

-- One bot tick. Returns an action table or nil (wait).
-- Mirrors bot_sim in tools/gen_levels.py.
local function bot_next_action(s)
  if s.crossing then return nil end
  if (s.time_left or 0) < 12 and (s.fan_left or 0) > 0 then
    return { "fan" }
  end
  if #s.queue == 0 then return nil end
  -- Heaviest first (first max wins, matching the Python scan).
  local hi, hw = 1, M.weight_of(s.queue[1])
  for i = 2, #s.queue do
    local w = M.weight_of(s.queue[i])
    if w > hw then hi, hw = i, w end
  end
  if hi ~= 1 then return { "front", hi } end
  -- Best fit: smallest sufficient remaining strength, lowest index
  -- on ties. If none suffices, send on the strongest plank left
  -- (it will break) rather than stalling forever.
  local best = nil
  for i = 1, 3 do
    local st = s.planks[i].strength
    if st >= hw and (not best or st < s.planks[best].strength) then
      best = i
    end
  end
  if not best then
    for i = 1, 3 do
      local st = s.planks[i].strength
      if st > 0 and (not best or st > s.planks[best].strength) then
        best = i
      end
    end
  end
  if not best then return nil end
  if s.sel_plank ~= best then return { "select", best } end
  return { "send" }
end

local function bot_apply(s, a)
  if a[1] == "fan" then
    M.use_fan(s)
  elseif a[1] == "front" then
    M.bring_to_front(s, a[2])
  elseif a[1] == "select" then
    M.select_plank(s, a[2])
  elseif a[1] == "send" then
    M.send(s)
  end
end

-- Advance the model. wall_elapsed is wall-clock seconds since level
-- start (socket.gettime precision, pauses excluded by the caller).
-- autoplay: the bot drives, one action per M.BOT_STEP of wall time.
function M.update(s, wall_elapsed, autoplay, inputs)
  if s.over then return end
  local prev = s.elapsed or 0
  s.elapsed = wall_elapsed or s.elapsed or 0
  local wall_dt = s.elapsed - prev
  if wall_dt < 0 then wall_dt = 0 end
  if wall_dt > 10 then wall_dt = 10 end
  s.time_left = (s.def.timer or 60) + (s.fan_bonus or 0) - s.elapsed
  -- Crossing animation resolves on wall time.
  if s.crossing then
    s.crossing.t = s.crossing.t + wall_dt
    if s.crossing.t >= s.crossing.dur then
      resolve_crossing(s)
      if s.over then
        s.last_elapsed = s.elapsed
        return
      end
    end
  end
  if s.time_left <= 0 then
    s.time_left = 0
    finish(s, false, "The storm arrived and the family is still outside.")
    s.last_elapsed = s.elapsed
    return
  end
  if autoplay then
    s.bot_acc = (s.bot_acc or 0) + wall_dt
    local nsteps = 0
    while s.bot_acc >= M.BOT_STEP and nsteps < 20 do
      s.bot_acc = s.bot_acc - M.BOT_STEP
      nsteps = nsteps + 1
      local a = bot_next_action(s)
      if not a then break end
      bot_apply(s, a)
      if s.over then break end
    end
    if nsteps >= 20 then s.bot_acc = 0 end
  end
  s.last_elapsed = s.elapsed
end

-- Autoplay bot (verification aid): kept for API symmetry; the bot
-- runs inside M.update via the autoplay flag.
function M.bot_act(s)
  if s.over then return nil end
  return bot_next_action(s)
end

return M

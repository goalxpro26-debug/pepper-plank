#!/usr/bin/env python3
"""Pepper Plank - level generator + bot mirror.

Generates main/levels.lua deterministically from the hand-designed
table below. The bot mirror is a line-for-line twin of the autoplay
bot in main/model.lua: sort the queue descending by weight (heaviest
first, while planks are strong), lay the plank with the smallest
sufficient remaining strength (best fit), SEND, repeat. The fan is
used only when the storm timer drops under 12s and uses remain.

The game: a Basque family queues on a rooftop to cross a gap to the
house door, carrying strings of red peppers, before a storm arrives.
You lay ONE of 3 planks for the member at the front of the queue.
Every crossing wears the plank down by that member's weight. If a
plank's remaining strength is less than the member's weight it breaks
mid-crossing: the member drops safely onto a striped awning below,
climbs back to the end of the queue, and that plank is gone. Tap any
queued member to bring them to the front. A big ceiling fan under the
pergola blows the storm back (+8 seconds) but wears out: limited
uses per level, shown as fan pips.

Score: +100 per member across, +50 per pepper string delivered,
time bonus (seconds left x 2), +150 no-break bonus. Stars: 3 at 92%,
2 at 75% of the mirror bot score. Missions rotate nobreak / peppers /
time15 / fan1.

Mirror timing: 6s overhead (level load + bot toggle in the harness),
0.15s per bot action, 0.95s per crossing. The real bot runs on wall
time, so its time bonus varies a little; scores must land within 5%.
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)

# kind -> (display name, base weight). Pepper string adds +1 weight.
KINDS = {
    "cat": ("Cat", 1),
    "kid": ("Kid", 2),
    "cousin": ("Cousin", 2),
    "grandma": ("Grandma", 3),
    "grandpa": ("Grandpa", 4),
    "mum": ("Mum", 4),
    "aunt": ("Aunt", 4),
    "dad": ("Dad", 5),
    "uncle": ("Uncle", 6),
}

NAMES = [
    "First Crossing", "Pepper Harvest", "Clouds Gather", "Fan Practice",
    "Grandma Knows", "The Heavy Uncle", "Wind Rising", "Full House",
    "Storm Warning", "Nine for Dinner", "The Last Planks", "Storm Night",
]

# members: (kind, pepper) in INITIAL queue order (shuffled on purpose,
# never already sorted descending, so reordering matters).
# planks: starting strengths of the 3 planks. Sum must cover the total
# family weight with shrinking slack as levels grow.
LEVELS = [
    dict(timer=60, fan=3, planks=[6, 7, 8], members=[
        ("kid", 0), ("mum", 0), ("cat", 0), ("dad", 1)]),
    dict(timer=60, fan=3, planks=[5, 7, 9], members=[
        ("grandma", 0), ("kid", 1), ("uncle", 0), ("cat", 0), ("mum", 0)]),
    dict(timer=58, fan=3, planks=[5, 8, 9], members=[
        ("dad", 0), ("grandma", 1), ("kid", 0), ("uncle", 1), ("cat", 0)]),
    dict(timer=58, fan=3, planks=[6, 8, 9], members=[
        ("mum", 1), ("cat", 0), ("dad", 0), ("kid", 0), ("grandma", 0),
        ("uncle", 0)]),
    dict(timer=56, fan=2, planks=[6, 8, 10], members=[
        ("uncle", 0), ("kid", 1), ("mum", 0), ("grandma", 1), ("dad", 0),
        ("cat", 0)]),
    dict(timer=56, fan=2, planks=[7, 9, 11], members=[
        ("dad", 1), ("grandma", 0), ("cat", 0), ("uncle", 0), ("kid", 0),
        ("mum", 1), ("cousin", 0)]),
    dict(timer=54, fan=2, planks=[7, 10, 12], members=[
        ("kid", 0), ("uncle", 1), ("grandpa", 0), ("cat", 1), ("mum", 0),
        ("dad", 0), ("grandma", 0)]),
    dict(timer=54, fan=2, planks=[8, 11, 13], members=[
        ("aunt", 0), ("cat", 0), ("dad", 1), ("kid", 0), ("uncle", 0),
        ("grandma", 1), ("mum", 0), ("cousin", 0)]),
    dict(timer=52, fan=1, planks=[9, 11, 14], members=[
        ("mum", 0), ("uncle", 1), ("kid", 1), ("grandpa", 0), ("cat", 0),
        ("dad", 0), ("aunt", 1), ("grandma", 0)]),
    dict(timer=52, fan=1, planks=[9, 13, 15], members=[
        ("grandma", 1), ("dad", 0), ("cousin", 0), ("uncle", 0), ("cat", 1),
        ("mum", 1), ("kid", 0), ("aunt", 0), ("grandpa", 0)]),
    dict(timer=50, fan=1, planks=[10, 12, 15], members=[
        ("kid", 1), ("aunt", 0), ("uncle", 1), ("cat", 0), ("dad", 1),
        ("grandma", 0), ("cousin", 0), ("mum", 0), ("grandpa", 1)]),
    dict(timer=50, fan=1, planks=[10, 13, 16], members=[
        ("dad", 0), ("cat", 0), ("mum", 1), ("uncle", 1), ("grandma", 1),
        ("kid", 0), ("grandpa", 0), ("aunt", 1), ("cousin", 1)]),
]

MISSIONS = ["nobreak", "peppers", "time15", "fan1"]
MISSION_TEXT = {
    "nobreak": "Break no planks",
    "peppers": "Deliver every pepper string",
    "time15": "Finish with 15s or more left",
    "fan1": "Use the fan at most once",
}

FAN_BONUS = 8


def weight(member):
    kind, pepper = member
    return KINDS[kind][1] + (1 if pepper else 0)


# ------------------------------------------------------------- bot mirror --
def bot_sim(level):
    """Simulate the autoplay bot. Returns dict with score etc.
    Mirrors bot_next_action + crossing resolution in main/model.lua."""
    queue = list(level["members"])          # front = index 0
    planks = list(level["planks"])          # remaining strength, 0 = gone
    fan_left = level["fan"]
    fan_used = 0
    fan_bonus = 0
    crossed = 0
    peppers = 0
    breaks = 0
    actions = 0
    crossings = 0
    elapsed = 6.0                            # harness overhead
    total_peppers = sum(p for _, p in queue)
    guard = 0
    while queue and guard < 500:
        guard += 1
        time_left = level["timer"] + fan_bonus - elapsed
        # Fan only if the storm is close and uses remain.
        if time_left < 12 and fan_left > 0:
            fan_left -= 1
            fan_used += 1
            fan_bonus += FAN_BONUS
            actions += 1
            elapsed += 0.15
            continue
        # Bring the heaviest queued member to the front (first max wins,
        # matching the Lua bot's strict > scan).
        hi = 0
        for i in range(1, len(queue)):
            if weight(queue[i]) > weight(queue[hi]):
                hi = i
        if hi != 0:
            queue.insert(0, queue.pop(hi))
            actions += 1
            elapsed += 0.15
            continue
        # Best fit: smallest sufficient remaining strength, lowest index
        # on ties. If none suffices, the bot still sends on the strongest
        # remaining plank (it will break) rather than stalling.
        w = weight(queue[0])
        best = None
        for i, s in enumerate(planks):
            if s >= w and (best is None or s < planks[best]):
                best = i
        if best is None:
            alive = [i for i, s in enumerate(planks) if s > 0]
            if not alive:
                break
            best = max(alive, key=lambda i: planks[i])
        actions += 2                         # select + send
        elapsed += 0.15 * 2 + 0.95
        crossings += 1
        member = queue.pop(0)
        if planks[best] >= w:
            planks[best] -= w
            crossed += 1
            if member[1]:
                peppers += 1
        else:
            planks[best] = 0
            breaks += 1
            queue.append(member)             # climbs back to the end
        if all(s == 0 for s in planks) and queue:
            break
    time_left = max(0.0, level["timer"] + fan_bonus - elapsed)
    won = not queue and time_left > 0
    score = crossed * 100 + peppers * 50 + int(time_left) * 2
    if breaks == 0:
        score += 150
    mission = MISSIONS[(level["number"] - 1) % 4]
    mission_ok = {
        "nobreak": breaks == 0,
        "peppers": peppers == total_peppers,
        "time15": time_left >= 15,
        "fan1": fan_used <= 1,
    }[mission]
    return dict(won=won, score=score, crossed=crossed, peppers=peppers,
                breaks=breaks, fan_used=fan_used, actions=actions,
                crossings=crossings, time_left=int(time_left),
                mission=mission, mission_ok=mission_ok)


def lua_members(members):
    parts = ['{ kind = "%s", pepper = %s }' % (k, "true" if p else "false")
             for k, p in members]
    return "{ " + ", ".join(parts) + " }"


def main():
    out = []
    out.append("-- Pepper Plank: level definitions. GENERATED by")
    out.append("-- tools/gen_levels.py - do not hand-edit; edit the")
    out.append("-- generator and re-run it. A Basque family queues on")
    out.append("-- a rooftop to cross a gap to the house door, carrying")
    out.append("-- strings of red peppers, before a storm arrives.")
    out.append("-- Lay one of 3 planks for the front member; every")
    out.append("-- crossing wears the plank by that member's weight;")
    out.append("-- a plank weaker than the member breaks and they drop")
    out.append("-- safely onto the awning and climb back. The ceiling")
    out.append("-- fan blows the storm back +8s but wears out.")
    out.append("-- Score: +100 per member, +50 per pepper string,")
    out.append("-- seconds left x 2, +150 no-break. Stars 92/75%.")
    out.append("local M = {}")
    out.append("")
    kinds = ", ".join('"%s"' % k for k in KINDS)
    out.append("M.KINDS = { %s }" % kinds)
    out.append("M.KIND_NAME = {")
    for k, (name, w) in KINDS.items():
        out.append('  %s = "%s",' % (k, name))
    out.append("}")
    out.append("M.KIND_WEIGHT = {")
    for k, (name, w) in KINDS.items():
        out.append("  %s = %d," % (k, w))
    out.append("}")
    out.append("M.FAN_BONUS = %d" % FAN_BONUS)
    out.append("")
    for n, lv in enumerate(LEVELS, 1):
        lv = dict(lv, number=n)
        sim = bot_sim(lv)
        total_w = sum(weight(m) for m in lv["members"])
        total_p = sum(lv["planks"])
        assert sim["won"], "L%d not won by bot: %s" % (n, sim)
        assert sim["breaks"] == 0, "L%d bot breaks a plank: %s" % (n, sim)
        s2 = int(0.75 * sim["score"])
        s3 = int(0.92 * sim["score"])
        out.append("M.LEVELS_%d = {" % n)
        out.append('  number = %d, name = "%s",' % (n, NAMES[n - 1]))
        out.append("  timer = %d, fan = %d," % (lv["timer"], lv["fan"]))
        out.append('  mission = { type = "%s", text = "%s" },' % (
            sim["mission"], MISSION_TEXT[sim["mission"]]))
        out.append("  stars = { s2 = %d, s3 = %d }," % (s2, s3))
        out.append("  bot_score = %d," % sim["score"])
        out.append("  planks = { %s }," % ", ".join(str(p)
                                                     for p in lv["planks"]))
        out.append("  members = %s," % lua_members(lv["members"]))
        out.append("}")
        out.append("")
        print("L%-2d members=%d weight=%d planksum=%d slack=%d timer=%d "
              "fan=%d bot=%d time_left=%d breaks=%d fan_used=%d "
              "mission=%s ok=%s s2=%d s3=%d" % (
                  n, len(lv["members"]), total_w, total_p, total_p - total_w,
                  lv["timer"], lv["fan"], sim["score"], sim["time_left"],
                  sim["breaks"], sim["fan_used"], sim["mission"],
                  sim["mission_ok"], s2, s3))
    out.append("M.LEVELS = {")
    for n in range(1, 13):
        out.append("  M.LEVELS_%d," % n)
    out.append("}")
    out.append("")
    out.append("function M.level_def(n)")
    out.append("  local d = M.LEVELS[n]")
    out.append("  return {")
    out.append("    number = d.number, name = d.name,")
    out.append("    timer = d.timer, fan = d.fan,")
    out.append("    mission = d.mission, stars = d.stars,")
    out.append("    bot_score = d.bot_score,")
    out.append("    planks = d.planks, members = d.members,")
    out.append("  }")
    out.append("end")
    out.append("")
    out.append("-- Endless: wave k reuses the level template")
    out.append("-- ((k-1) % 12) + 1 with the queue rotated by the wave,")
    out.append("-- so every wave is a proven-solvable family in a fresh")
    out.append("-- order. Timer 32s; 3 failed waves end the run.")
    out.append("function M.endless_def(wave)")
    out.append("  local t = M.level_def(((wave - 1) % 12) + 1)")
    out.append("  t.number = wave")
    out.append('  t.name = "Storm Wave " .. wave')
    out.append("  t.timer = 32")
    out.append("  t.endless = true")
    out.append("  local rot = (wave - 1) % #t.members")
    out.append("  if rot > 0 then")
    out.append("    local ms = {}")
    out.append("    for i = 1, #t.members do")
    out.append("      ms[i] = t.members[((i + rot - 1) % #t.members) + 1]")
    out.append("    end")
    out.append("    t.members = ms")
    out.append("  end")
    out.append("  return t")
    out.append("end")
    out.append("")
    out.append("return M")
    out.append("")
    path = os.path.join(PROJ, "main", "levels.lua")
    with open(path, "w") as f:
        f.write("\n".join(out))
    print("wrote", path)


if __name__ == "__main__":
    main()

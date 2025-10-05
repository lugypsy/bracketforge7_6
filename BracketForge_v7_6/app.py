# app.py — BracketForge v7.6
import csv
import pandas as pd
import streamlit as st

st.set_page_config(page_title="BracketForge v7.6", page_icon="⚔️", layout="wide")
st.title("⚔️ BracketForge — War Role Calculator (v7.6)")

LEVELS = list(range(1, 21))
MAG_POINTS = [300,330,365,400,440,485,535,590,650,715,785,865,950,1045,1150,1265,1390,1530,1685,1855]
SB_POINTS  = [700,850,1000,1150,1300,1450,1600,1750,1900,2050,2200,2300,2500,2650,2800,2950,3100,3250,3400,3550]
MAG_LOOKUP = {lvl: pts for lvl, pts in zip(LEVELS, MAG_POINTS)}
SB_LOOKUP  = {lvl: pts for lvl, pts in zip(LEVELS, SB_POINTS)}
def pts_mag(level): 
    try: return MAG_LOOKUP.get(int(level), 0)
    except: return 0
def pts_sb(level):
    try: return SB_LOOKUP.get(int(level), 0)
    except: return 0

ROLES = ["SB-only (3 SB)", "1 SB + 7 Mag", "2 SB + 3 Mag", "Mag-only (10 Mag)"]
ROLE_DEFS = {
    "SB-only (3 SB)":     {"sb": 3, "mag": 0,  "e": (7,0)},
    "1 SB + 7 Mag":       {"sb": 1, "mag": 7,  "e": (7,14)},
    "2 SB + 3 Mag":       {"sb": 2, "mag": 3,  "e": (14,6)},
    "Mag-only (10 Mag)":  {"sb": 0, "mag":10,  "e": (0,20)},
}
ROLE_ORDER = ["SB-only (3 SB)", "1 SB + 7 Mag", "2 SB + 3 Mag", "Mag-only (10 Mag)"]

def allowed_roles_for_player(sb_lv, mg_lv):
    ok = []
    if sb_lv>0: ok.append("SB-only (3 SB)")
    if mg_lv>0: ok.append("Mag-only (10 Mag)")
    if sb_lv>0 and mg_lv>0:
        ok.append("2 SB + 3 Mag"); ok.append("1 SB + 7 Mag")
    return ok

def invalid_reasons(role, sb_lv, mg_lv):
    issues=[]
    if role in ("SB-only (3 SB)", "1 SB + 7 Mag", "2 SB + 3 Mag") and sb_lv<=0: issues.append("SB Level=0")
    if role in ("Mag-only (10 Mag)", "1 SB + 7 Mag", "2 SB + 3 Mag") and mg_lv<=0: issues.append("Mag Level=0")
    return issues

def evaluate(role, sb_lv, mg_lv, energy_spendable):
    if role in ("SB-only (3 SB)", "1 SB + 7 Mag", "2 SB + 3 Mag") and sb_lv<=0: return 0,0,0,0,0
    if role in ("Mag-only (10 Mag)", "1 SB + 7 Mag", "2 SB + 3 Mag") and mg_lv<=0: return 0,0,0,0,0
    if role=="SB-only (3 SB)":
        sb=energy_spendable//7; mg=0
    elif role=="Mag-only (10 Mag)":
        sb=0; mg=energy_spendable//2
    elif role=="2 SB + 3 Mag":
        packs=energy_spendable//20; sb=2*packs; mg=3*packs
    elif role=="1 SB + 7 Mag":
        packs=energy_spendable//21; sb=1*packs; mg=7*packs
    else:
        sb=mg=0
    sb_pts = sb*pts_sb(sb_lv); mg_pts=mg*pts_mag(mg_lv)
    e_used = sb*7 + mg*2
    return sb,mg,sb_pts,mg_pts,e_used

st.sidebar.header("Mode")
mode = st.sidebar.radio("Choose mode", ["Energy Window (JP Strategy)", "Bracket Targets (13/19/25)"], index=0)
st.sidebar.header("Team size")
team_size = st.sidebar.number_input("How many players?", min_value=10, max_value=25, value=25, step=1)
st.sidebar.header("Bracket")
bracket_quick = st.sidebar.selectbox("Bracket (reference only for Energy Window)", ["25","19","13"], index=0)

if mode.startswith("Energy"):
    st.sidebar.subheader("Energy Window — JP Strategy")
    duration_min = st.sidebar.number_input("Play window (minutes)", min_value=5, max_value=120, value=30, step=5)
    regen_mode = st.sidebar.selectbox("Energy regen", ["Standard (1 per 3 min)","GLW (1 per 1 min)","Custom"], index=0)
    if regen_mode=="Standard (1 per 3 min)": tick_minutes=3
    elif regen_mode=="GLW (1 per 1 min)": tick_minutes=1
    else: tick_minutes = st.sidebar.number_input("Custom: 1 energy every ... minutes", min_value=1, max_value=10, value=3, step=1)
    energy_cap = st.sidebar.number_input("Energy cap per player", min_value=1, max_value=50, value=21, step=1)
    start_energy = st.sidebar.number_input("Starting energy per player", min_value=0, max_value=50, value=21, step=1)
    reserve_opener = st.sidebar.checkbox("Reserve 6× Mag for opener", value=True)
    auto_btn = st.sidebar.button("⚡ Auto-Assign Roles (JP Strategy)")
else:
    st.sidebar.subheader("Bracket Targets")
    bracket = st.sidebar.selectbox("Bracket to match", ["25","19","13"], index=["25","19","13"].index(bracket_quick))
    jp_energy = st.sidebar.number_input("Energy per player in 30 minutes", min_value=1, max_value=30, value=21, step=1)
    auto_btn = st.sidebar.button("⚡ Auto-Assign Roles (Match Bracket Targets)")

with st.sidebar.expander("Points matrix (built-in)"):
    st.table({"Level": LEVELS, "Mag": MAG_POINTS, "SB": SB_POINTS})

ROSTER_KEY = "roster_df_v76"
def _blank_df(start, end):
    return pd.DataFrame({
        "name":      [f"Player {i}" for i in range(start, end+1)],
        "mag_level": [0]*(end-start+1),
        "sb_level":  [0]*(end-start+1),
        "role":      ["— Select —"]*(end-start+1),
    })
if ROSTER_KEY not in st.session_state:
    st.session_state[ROSTER_KEY] = _blank_df(1, team_size)

df = st.session_state[ROSTER_KEY]
cur = len(df)
if team_size != cur:
    if team_size > cur:
        df = pd.concat([df, _blank_df(cur+1, team_size)], ignore_index=True)
    else:
        df = df.iloc[:team_size].copy()
    st.session_state[ROSTER_KEY] = df

st.subheader("Roster (manual entry)")
edited_df = st.data_editor(
    st.session_state[ROSTER_KEY],
    num_rows="dynamic",
    use_container_width=True,
    hide_index=True,
    column_config={
        "name":      st.column_config.TextColumn("Name", width="medium"),
        "mag_level": st.column_config.NumberColumn("Mag Level", min_value=0, max_value=20, step=1),
        "sb_level":  st.column_config.NumberColumn("SB Level", min_value=0, max_value=20, step=1),
        "role":      st.column_config.SelectboxColumn("Assigned Role", options=["— Select —"] + ROLES),
    },
    key="editor_v76",
)
df2 = edited_df.copy(deep=True)
for col in ["mag_level", "sb_level"]:
    df2[col] = pd.to_numeric(df2[col], errors="coerce").fillna(0).astype("int64")
st.session_state[ROSTER_KEY] = df2
df = df2

def spendable(start, cap, mins, tick): return min(start, cap) + (mins//tick)
def role_casts_at_energy(energy_per_player):
    return {
        "SB-only (3 SB)"    : (energy_per_player//7, 0),
        "Mag-only (10 Mag)" : (0, energy_per_player//2),
        "2 SB + 3 Mag"      : (2*(energy_per_player//20), 3*(energy_per_player//20)),
        "1 SB + 7 Mag"      : (1*(energy_per_player//21), 7*(energy_per_player//21)),
    }
def role_value(i, role_name, packs_map):
    r = df.iloc[i]
    sb_casts, mg_casts = packs_map[role_name]
    return sb_casts * pts_sb(r["sb_level"]) + mg_casts * pts_mag(r["mag_level"])

def jp_auto_assign(df, energy_per_player, reserve_opener=True):
    n = len(df)
    packs = role_casts_at_energy(energy_per_player)
    idx_sb_only   = [i for i,r in df.iterrows() if r["sb_level"]>0 and r["mag_level"]<=0]
    idx_mag_only  = [i for i,r in df.iterrows() if r["mag_level"]>0 and r["sb_level"]<=0]
    idx_hybrids   = [i for i,r in df.iterrows() if r["sb_level"]>0 and r["mag_level"]>0]
    base_SB = len(idx_sb_only)  * packs["SB-only (3 SB)"][0]
    base_MG = len(idx_mag_only) * packs["Mag-only (10 Mag)"][1]
    H = len(idx_hybrids)
    best_tuple = None
    best_split = None
    def leftover(role_name, E):
        if role_name in ("SB-only (3 SB)", "1 SB + 7 Mag"): used = 21
        elif role_name in ("Mag-only (10 Mag)", "2 SB + 3 Mag"): used = 20
        else: used = 0
        return max(0, E - used)
    for a in range(0, H+1):
        for b in range(0, H-a+1):
            c = H - a - b
            sb = base_SB + a*packs["SB-only (3 SB)"][0] + b*packs["2 SB + 3 Mag"][0] + c*packs["1 SB + 7 Mag"][0]
            mg = base_MG + a*packs["SB-only (3 SB)"][1] + b*packs["2 SB + 3 Mag"][1] + c*packs["1 SB + 7 Mag"][1] + len(idx_mag_only)*packs["Mag-only (10 Mag)"][1]
            opener = 6 if reserve_opener else 0
            mg_after = max(0, mg - opener)
            cycles = min(sb, mg_after // 3)
            bad = 0
            bad += sum(1 for _ in idx_mag_only if leftover("Mag-only (10 Mag)", energy_per_player) >= 2)
            bad += sum(1 for _ in idx_sb_only  if leftover("SB-only (3 SB)",   energy_per_player) >= 2)
            bad += sum(1 for _ in range(a) if leftover("SB-only (3 SB)",   energy_per_player) >= 2)
            bad += sum(1 for _ in range(b) if leftover("2 SB + 3 Mag",     energy_per_player) >= 2)
            bad += sum(1 for _ in range(c) if leftover("1 SB + 7 Mag",     energy_per_player) >= 2)
            key = (cycles, -bad)
            if (best_tuple is None) or (key > best_tuple):
                best_tuple = key
                best_split = (a, b, c, cycles, sb, mg)
    a, b, c, best_cycles, total_SB, total_MG = best_split
    used = set(); roles_out = ["— Select —"] * n
    for i in idx_mag_only: roles_out[i] = "Mag-only (10 Mag)"; used.add(i)
    for i in idx_sb_only:  roles_out[i] = "SB-only (3 SB)";   used.add(i)
    cand = [i for i in idx_hybrids if i not in used]
    order = sorted(cand, key=lambda i: role_value(i, "SB-only (3 SB)", packs), reverse=True)[:a]
    for i in order: roles_out[i] = "SB-only (3 SB)"; used.add(i)
    cand = [i for i in idx_hybrids if i not in used]
    order = sorted(cand, key=lambda i: role_value(i, "2 SB + 3 Mag", packs), reverse=True)[:b]
    for i in order: roles_out[i] = "2 SB + 3 Mag"; used.add(i)
    cand = [i for i in idx_hybrids if i not in used]
    order = sorted(cand, key=lambda i: role_value(i, "1 SB + 7 Mag", packs), reverse=True)[:c]
    for i in order: roles_out[i] = "1 SB + 7 Mag"; used.add(i)
    SB = MG = SBP = MGP = E_used = 0
    for i, r in df.iterrows():
        sb, mg, sbp, mgp, eu = evaluate(roles_out[i], r["sb_level"], r["mag_level"], energy_per_player)
        SB += sb; MG += mg; SBP += sbp; MGP += mgp; E_used += eu
    opener = 6 if reserve_opener else 0
    cycles = min(SB, max(0, MG - opener) // 3)
    kills  = cycles + (1 if reserve_opener and MG >= 6 else 0)
    summary = {"SB": SB, "Mag": MG, "cycles": cycles, "kills": kills, "SB_points": SBP, "Mag_points": MGP, "points_total": SBP+MGP, "energy_used": E_used}
    return roles_out, summary

BRACKETS_META = {"25": {"sb":39,"mag":123,"cycles":39,"kills":40},
                 "19": {"sb":29,"mag":93, "cycles":29,"kills":30},
                 "13": {"sb":20,"mag":66, "cycles":20,"kills":21}}

def bracket_auto_assign(df, bracket):
    target = BRACKETS_META[bracket]
    TSB, TMG = target["sb"], target["mag"]
    n = len(df)
    sb_cap_idx = [i for i,r in df.iterrows() if r["sb_level"]>0]
    mag_cap_idx = [i for i,r in df.iterrows() if r["mag_level"]>0]
    if len(sb_cap_idx)==0 or len(mag_cap_idx)==0:
        return None, "Not enough SB- or Mag-capable players."
    def role_value_idx(i, role_name):
        r = df.iloc[i]
        sb = ROLE_DEFS[role_name]["sb"]; mg = ROLE_DEFS[role_name]["mag"]
        return sb*pts_sb(r["sb_level"]) + mg*pts_mag(r["mag_level"])
    best_roles=None; best_pts=-1
    for a in range(0, TSB//3 + 1):
        rem_sb = TSB - 3*a
        for c in range(0, rem_sb//2 + 1):
            b = rem_sb - 2*c
            if b<0: continue
            mag_needed = TMG - (7*b + 3*c)
            if mag_needed<0 or mag_needed%10!=0: continue
            d = mag_needed//10
            if a+b+c > len(sb_cap_idx): continue
            if b+c+d > len(mag_cap_idx): continue
            if a+b+c+d > n: continue
            used=set(); roles=["— Select —"]*n; points=0
            chosen = sorted((i for i in sb_cap_idx if i not in used), key=lambda j: role_value_idx(j,"SB-only (3 SB)"), reverse=True)[:a]
            if len(chosen)<a: continue
            for i in chosen: roles[i]="SB-only (3 SB)"; used.add(i); points+=role_value_idx(i,"SB-only (3 SB)")
            chosen = sorted((i for i in sb_cap_idx if i not in used), key=lambda j: role_value_idx(j,"2 SB + 3 Mag"), reverse=True)[:c]
            if len(chosen)<c: continue
            for i in chosen: roles[i]="2 SB + 3 Mag"; used.add(i); points+=role_value_idx(i,"2 SB + 3 Mag")
            chosen = sorted((i for i in sb_cap_idx if i not in used), key=lambda j: role_value_idx(j,"1 SB + 7 Mag"), reverse=True)[:b]
            if len(chosen)<b: continue
            for i in chosen: roles[i]="1 SB + 7 Mag"; used.add(i); points+=role_value_idx(i,"1 SB + 7 Mag")
            remain=[i for i in range(n) if i not in used and i in mag_cap_idx]
            if len(remain)<d: continue
            chosen = sorted(remain, key=lambda j: role_value_idx(j,"Mag-only (10 Mag)"), reverse=True)[:d]
            for i in chosen: roles[i]="Mag-only (10 Mag)"; used.add(i); points+=role_value_idx(i,"Mag-only (10 Mag)")
            if points>best_pts:
                best_pts=points; best_roles=roles
    if best_roles is None:
        return None, "No feasible exact assignment found. Check SB/Mag-capable counts vs targets."
    return best_roles, None

if mode.startswith("Energy") and auto_btn:
    E = spendable(start_energy, energy_cap, duration_min, tick_minutes)
    roles_new, info = jp_auto_assign(df, E, reserve_opener=reserve_opener)
    df_assigned = df.copy(); df_assigned["role"] = roles_new
    st.session_state[ROSTER_KEY] = df_assigned
    st.success(f"JP Strategy: SB={info['SB']}, Mag={info['Mag']}, Cycles={info['cycles']}, Kills={info['kills']}, Energy used={info['energy_used']}.")
    st.experimental_rerun()

if mode.startswith("Bracket") and auto_btn:
    roles, err = bracket_auto_assign(df, bracket)
    if err: st.error(err)
    else:
        df_assigned = df.copy(); df_assigned["role"] = roles
        st.session_state[ROSTER_KEY] = df_assigned
        st.success(f"Assigned roles to match bracket {bracket} targets.")
        st.experimental_rerun()

st.subheader("Summary")

def compute_energy_mode(df):
    E = spendable(start_energy, energy_cap, duration_min, tick_minutes)
    SB=MG=SBP=MGP=EU=0; invalid_list=[]
    per_rows=[]
    for _, r in df.iterrows():
        issues = invalid_reasons(r["role"], r["sb_level"], r["mag_level"])
        if issues and r["role"]!="— Select —": invalid_list.append((r["name"], r["role"], ", ".join(issues)))
        sb,mg,sbp,mgp,eu = evaluate(r["role"], r["sb_level"], r["mag_level"], E)
        SB+=sb; MG+=mg; SBP+=sbp; MGP+=mgp; EU+=eu
        per_rows.append({
            "name":r["name"], "mag_level":r["mag_level"], "sb_level":r["sb_level"], "role":r["role"],
            "pts_per_mag":pts_mag(r["mag_level"]), "pts_per_sb":pts_sb(r["sb_level"]),
            "mag_casts":mg, "sb_casts":sb, "mag_points":mgp, "sb_points":sbp,
            "player_points":sbp+mgp, "energy_used":eu
        })
    opener=6 if reserve_opener else 0
    if MG<opener: cycles=0; kills=0
    else:
        mg_after = MG-opener; cycles=min(SB, mg_after//3); kills = cycles + (1 if reserve_opener else 0)
    total_attacks = SB + MG
    return E, per_rows, SB, MG, SBP, MGP, EU, cycles, kills, total_attacks, invalid_list

def compute_bracket_mode(df, bracket):
    meta = {"25": {"sb":39,"mag":123,"cycles":39,"kills":40},
            "19": {"sb":29,"mag":93, "cycles":29,"kills":30},
            "13": {"sb":20,"mag":66, "cycles":20,"kills":21}}[bracket]
    total_sb = sum(ROLE_DEFS.get(r.role, {"sb":0})["sb"] for r in df.itertuples())
    total_mag = sum(ROLE_DEFS.get(r.role, {"mag":0})["mag"] for r in df.itertuples())
    SBP = sum(ROLE_DEFS.get(r.role, {"sb":0})["sb"] * pts_sb(r.sb_level) for r in df.itertuples())
    MGP = sum(ROLE_DEFS.get(r.role, {"mag":0})["mag"] * pts_mag(r.mag_level) for r in df.itertuples())
    total_pts = SBP + MGP
    E_used = sum(sum(ROLE_DEFS.get(r.role, {"e":(0,0)})["e"]) for r in df.itertuples())
    return meta, total_sb, total_mag, SBP, MGP, total_pts, E_used

def render_role_counts(df):
    counts = df["role"].value_counts()
    order = ["SB-only (3 SB)","1 SB + 7 Mag","2 SB + 3 Mag","Mag-only (10 Mag)"]
    line = " | ".join([f"{label}: **{int(counts.get(label,0))}**" for label in order])
    st.markdown("**Role counts:** " + line)

if mode.startswith("Energy"):
    E, per, SB, MG, SBP, MGP, EU, cycles, kills, total_attacks, invalid_list = compute_energy_mode(df)
    c0,c1,c2,c3 = st.columns(4)
    c0.metric("Bracket (reference)", bracket_quick)
    c1.metric("Spendable energy / player (per player)", E)
    c2.metric("Cycles (SB + 3×Mag)", int(cycles))
    c3.metric("Number of kills", int(kills))
    d0,d1,d2,d3 = st.columns(4)
    d0.metric("SB Points", int(SBP))
    d1.metric("Mag Points", int(MGP))
    d2.metric("Number of SB casted", int(SB))
    d3.metric("Number of Mag casted", int(MG))
    e0,e1,e2 = st.columns(3)
    e0.metric("Grand Total (team)", int(SBP+MGP))
    e1.metric("Total number of attacks casted", int(total_attacks))
    e2.metric("Total Energy Used", int(EU))
    render_role_counts(df)
    st.caption("Energy Window uses JP Round Strategy: maximize cycles after a 6×Mag opener (if enabled), then minimize ≥2e leftovers, then maximize points.")
    if invalid_list:
        with st.expander(f"⚠️ {len(invalid_list)} invalid role assignment(s) — not counted", expanded=True):
            for name, role, reason in invalid_list[:60]:
                st.write(f"- **{name}** → **{role}** ({reason})")
    st.divider(); st.subheader("Plan Details")
    plan_cols = ["name","mag_level","sb_level","role","pts_per_mag","pts_per_sb","mag_casts","sb_casts","mag_points","sb_points","player_points","energy_used"]
    st.dataframe(pd.DataFrame(per)[plan_cols], use_container_width=True, hide_index=True)
    out = csv.StringIO()
    w = csv.DictWriter(out, fieldnames=plan_cols); w.writeheader(); w.writerows(pd.DataFrame(per)[plan_cols].to_dict("records"))
    st.download_button("Download Plan CSV", data=out.getvalue().encode("utf-8"), file_name="bracketforge_v7_6_window_plan.csv", mime="text/csv")
else:
    meta, total_sb, total_mag, SBP, MGP, total_pts, E_used = compute_bracket_mode(df, bracket)
    def friendly(curr, targ, label):
        diff = curr - targ
        if diff==0: return f"{label}: {curr} / {targ} — On target"
        if diff<0:  return f"{label}: {curr} / {targ} — Need {-diff} more"
        return f"{label}: {curr} / {targ} — Over by {diff}"
    c1,c2,c3 = st.columns(3)
    c1.write("**" + friendly(total_sb, meta["sb"], "SB") + "**")
    c2.write("**" + friendly(total_mag, meta["mag"], "Mag") + "**")
    c3.metric("Grand Total Points", int(total_pts))
    c4,c5 = st.columns(2)
    c4.metric("Energy used", int(E_used))
    c5.metric("Energy available", int(team_size * jp_energy))
    render_role_counts(df)
    st.caption("Bracket Targets match exact SB/Mag totals for the chosen bracket, then maximize points within those constraints.")
    invalid=[(r.name,r.role,", ".join(invalid_reasons(r.role,r.sb_level,r.mag_level))) 
             for r in df.itertuples() if r.role!="— Select —" and invalid_reasons(r.role,r.sb_level,r.mag_level)]
    if invalid:
        with st.expander(f"⚠️ {len(invalid)} invalid role assignment(s) — casts/points ignored", expanded=True):
            for name, role, reason in invalid[:60]:
                st.write(f"- **{name}** → **{role}** ({reason})")
    st.divider(); st.subheader("Plan Details")
    table = []
    for r in df.itertuples():
        sb = ROLE_DEFS.get(r.role, {"sb":0})["sb"]
        mg = ROLE_DEFS.get(r.role, {"mag":0})["mag"]
        table.append({
            "name": r.name, "mag_level": r.mag_level, "sb_level": r.sb_level, "role": r.role,
            "mag_casts": mg, "sb_casts": sb,
            "pts_per_mag": pts_mag(r.mag_level), "pts_per_sb": pts_sb(r.sb_level),
            "mag_points": mg * pts_mag(r.mag_level),
            "sb_points": sb * pts_sb(r.sb_level),
            "player_points": mg * pts_mag(r.mag_level) + sb * pts_sb(r.sb_level),
        })
    st.dataframe(pd.DataFrame(table), use_container_width=True, hide_index=True)
    out = csv.StringIO()
    w = csv.DictWriter(out, fieldnames=list(table[0].keys()) if table else []); w.writeheader(); [w.writerow(x) for x in table]
    st.download_button("Download Plan CSV", data=out.getvalue().encode("utf-8"), file_name="bracketforge_v7_6_bracket_plan.csv", mime="text/csv")

st.caption("BracketForge v7.6 — Built-in MAG/SB points matrix; manual roster entry; JP Round Strategy in Energy Window; exact totals in Bracket Targets.")

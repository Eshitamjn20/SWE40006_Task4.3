import os, sqlite3, json, time, datetime as dt
from contextlib import closing
from flask import Flask, request, jsonify, Response

# -----------------------------------------------------------------------------
# Config & DB
# -----------------------------------------------------------------------------
DATA_DIR = os.getenv("POMO_DATA_DIR", "/data")
os.makedirs(DATA_DIR, exist_ok=True)
DB_PATH = os.path.join(DATA_DIR, "pomo.db")

app = Flask(__name__)

def connect():
    conn = sqlite3.connect(DB_PATH, detect_types=sqlite3.PARSE_DECLTYPES)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with connect() as con, closing(con.cursor()) as cur:
        # Pomodoro sessions
        cur.execute("""
        CREATE TABLE IF NOT EXISTS sessions(
          id INTEGER PRIMARY KEY,
          kind TEXT NOT NULL,          -- 'focus' or 'break'
          started_at TEXT NOT NULL,    -- ISO UTC
          ended_at   TEXT NOT NULL,    -- ISO UTC
          minutes    INTEGER NOT NULL
        );
        """)
        # Habits
        cur.execute("""
        CREATE TABLE IF NOT EXISTS habits(
          id INTEGER PRIMARY KEY,
          name TEXT NOT NULL,
          created_at TEXT NOT NULL
        );
        """)
        cur.execute("""
        CREATE TABLE IF NOT EXISTS habit_logs(
          id INTEGER PRIMARY KEY,
          habit_id INTEGER NOT NULL,
          date TEXT NOT NULL,          -- 'YYYY-MM-DD'
          UNIQUE(habit_id, date),
          FOREIGN KEY(habit_id) REFERENCES habits(id) ON DELETE CASCADE
        );
        """)
        # Tasks (NEW)
        cur.execute("""
        CREATE TABLE IF NOT EXISTS tasks(
          id INTEGER PRIMARY KEY,
          title TEXT NOT NULL,
          due_date TEXT,               -- 'YYYY-MM-DD' or NULL
          done INTEGER DEFAULT 0,      -- 0/1
          created_at TEXT NOT NULL
        );
        """)
        con.commit()

def iso_utc(ts=None):
    if ts is None: ts = dt.datetime.utcnow()
    if isinstance(ts, (int,float)): ts = dt.datetime.utcfromtimestamp(ts)
    return ts.replace(microsecond=0).isoformat() + "Z"

def today_str():
    return dt.datetime.utcnow().date().isoformat()

def date_n_days_ago(n):
    return (dt.datetime.utcnow().date() - dt.timedelta(days=n)).isoformat()

init_db()

# -----------------------------------------------------------------------------
# HTML (single page UI)
# -----------------------------------------------------------------------------
HTML = """<!doctype html>
<html><head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width,initial-scale=1"/>
<title>Productivity Dashboard — Pomodoro • Habits • Tasks</title>
<style>
:root{
  --bg1:#eef6ff; --bg2:#fff2e8; --card:#ffffff; --text:#0f172a; --muted:#64748b;
  --accent:#2563eb; --accent2:#f97316; --ok:#10b981; --bad:#ef4444;
}
*{box-sizing:border-box}
body{
  margin:0; min-height:100vh; display:grid; place-items:start center;
  background:linear-gradient(120deg,var(--bg1),var(--bg2)); background-size:200% 200%;
  font-family:ui-sans-serif,system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif; color:var(--text);
  padding:24px;
}
.container{
  width:min(1200px,95vw); display:grid; gap:18px;
  grid-template-columns: 1.2fr 1fr; align-items:start;
}
.card{
  background:rgba(255,255,255,.95); border-radius:16px; padding:18px 16px;
  box-shadow:0 16px 36px rgba(2,6,23,.12);
}
h1{margin:0 0 6px; color:#0b3b60;}
h2{margin:8px 0 14px;}
.muted{color:var(--muted)}
label{font-weight:600}
.row{display:flex; gap:10px; flex-wrap:wrap; align-items:center}
input[type=number], input[type=text], input[type=date]{padding:10px; border:1px solid #cbd5e1; border-radius:10px}
button{border:0; border-radius:12px; padding:10px 16px; font-weight:700; color:#fff;
  background:linear-gradient(135deg,var(--accent),var(--accent2)); cursor:pointer}
button.secondary{background:#0ea5e9}
button.danger{background:#ef4444}
.timer{display:grid; gap:10px; justify-items:center; padding:6px 0 12px;}
.time{font-size:54px; font-weight:900; letter-spacing:2px;}
.badge{padding:2px 8px; border-radius:10px; background:#e2e8f0; color:#334155; font-weight:700}
.grid{display:grid; gap:8px}
.kv{display:flex; justify-content:space-between; border:1px solid #e5e7eb; padding:8px 10px; border-radius:10px; background:#f8fafc}
.hr{height:1px; background:#e5e7eb; margin:10px 0}
.footer{margin-top:8px; text-align:center; color:var(--muted); font-size:12px}
.bar{height:10px; background:#e2e8f0; border-radius:999px; overflow:hidden}
.fill{height:10px; background:linear-gradient(90deg,#22c55e,#3b82f6); width:0%}
.habits li, .tasks li{display:flex; gap:10px; align-items:center; justify-content:space-between; padding:8px 6px; border-bottom:1px dashed #e5e7eb}
.habits li:last-child, .tasks li:last-child{border-bottom:0}
.streak{font-weight:700; color:var(--ok)}
.small{font-size:12px; color:var(--muted)}
.chk{width:20px; height:20px; cursor:pointer}
.title.done{text-decoration:line-through; color:#94a3b8}
.danger-sm{background:#ef4444; color:#fff; border:0; padding:6px 10px; border-radius:8px; cursor:pointer}
.due{font-size:12px; color:#6366f1; font-weight:700}

/* NEW: stack Habits & Tasks with space between them */
.right-col{
  display:flex;
  flex-direction:column;
  gap:24px; /* adjust spacing between Habits and Tasks */
}
</style>
</head>
<body>
<div class="container">

  <!-- LEFT: Pomodoro -->
  <section class="card">
    <h1>Pomodoro</h1>
    <div class="row">
      <label>Focus (min)</label><input type="number" id="focusM" value="25" min="1" style="width:80px">
      <label>Break (min)</label><input type="number" id="breakM" value="5" min="1" style="width:80px">
    </div>
    <div class="timer">
      <div id="mode" class="badge">FOCUS</div>
      <div id="time" class="time">25:00</div>
      <div class="row">
        <button id="startBtn">Start</button>
        <button id="pauseBtn" class="secondary">Pause</button>
        <button id="resetBtn" class="danger">Reset</button>
      </div>
    </div>
    <div class="hr"></div>
    <h2>Today</h2>
    <div class="grid">
      <div class="kv"><div>Focus sessions</div><div><b id="todayFocus">0</b></div></div>
      <div class="kv"><div>Break sessions</div><div><b id="todayBreak">0</b></div></div>
      <div class="kv"><div>Total focus minutes</div><div><b id="todayMinutes">0</b></div></div>
    </div>
    <div class="hr"></div>
    <h2>Last 7 days</h2>
    <div class="kv"><div>Focus minutes</div><div><b id="wkMinutes">0</b></div></div>
    <div class="bar"><div id="wkBar" class="fill"></div></div>
    <div class="footer small">Data saved locally and persisted in Docker volume.</div>
  </section>

  <!-- RIGHT: Habits + Tasks stacked -->
  <div class="right-col">
    <section class="card">
      <h1>Habits</h1>
      <div class="row">
        <input id="habitName" type="text" placeholder="e.g. Read 20 pages" style="flex:1 1 auto">
        <button onclick="addHabit()">Add</button>
      </div>
      <ul id="habits" class="habits"></ul>
      <div class="footer small">Click ✓ to mark today. Streaks auto-calc by consecutive days.</div>
    </section>

    <section class="card">
      <h1>Tasks</h1>
      <div class="row">
        <input id="taskTitle" type="text" placeholder="Task title…" style="flex:1 1 auto">
        <input id="taskDue" type="date">
        <button onclick="addTask()">Add</button>
      </div>
      <ul id="tasks" class="tasks"></ul>
      <div class="footer small">Use the checkbox to mark done. Due date is optional.</div>
    </section>
  </div>

</div>

<script>
/* ---------------- Pomodoro ---------------- */
let mode = 'focus';
let totalSeconds = 25*60;
let timer = null;
let startedAt = null;

const el = id => document.getElementById(id);
function fmt(n){ n=Math.max(0,n); const m = Math.floor(n/60), s = n%60; return `${String(m).padStart(2,'0')}:${String(s).padStart(2,'0')}`; }
function setMode(m){
  mode=m;
  const mins = m==='focus'? +el('focusM').value : +el('breakM').value;
  totalSeconds = mins*60;
  el('mode').textContent = m.toUpperCase();
  el('mode').style.background = m==='focus' ? '#dbeafe' : '#fee2e2';
  el('time').textContent = fmt(totalSeconds);
}
setMode('focus');

el('startBtn').onclick = ()=> {
  if(timer) return;
  if(!startedAt) startedAt = Date.now();
  timer = setInterval(tick, 1000);
};
el('pauseBtn').onclick = ()=> { if(timer){ clearInterval(timer); timer=null; } };
el('resetBtn').onclick = ()=> { if(timer){ clearInterval(timer); timer=null; } startedAt=null; setMode(mode); };

function tick(){
  totalSeconds--;
  el('time').textContent = fmt(totalSeconds);
  if(totalSeconds<=0){
    clearInterval(timer); timer=null;
    const durMin = (Date.now()-startedAt)/60000;
    startedAt=null;
    fetch('/api/session', {method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({ kind: mode, minutes: Math.max(1, Math.round(durMin)) })
    }).then(r=>r.json()).then(()=> refreshStats());
    setMode(mode==='focus' ? 'break' : 'focus'); // auto switch
  }
}
el('focusM').addEventListener('change', ()=> mode==='focus'&&setMode('focus'));
el('breakM').addEventListener('change', ()=> mode==='break'&&setMode('break'));

/* ---------------- Stats & Habits ---------------- */
function refreshStats(){
  fetch('/api/stats').then(r=>r.json()).then(data=>{
    el('todayFocus').textContent = data.today.focus;
    el('todayBreak').textContent = data.today.break;
    el('todayMinutes').textContent = data.today.focus_minutes;
    el('wkMinutes').textContent = data.week.focus_minutes;
    el('wkBar').style.width = `${Math.min(100, Math.round(data.week.focus_minutes/300*100))}%`;
  });
  loadHabits();
  loadTasks();
}

function addHabit(){
  const name = el('habitName').value.trim();
  if(!name) return;
  fetch('/api/habits', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({name})})
  .then(()=>{ el('habitName').value=''; loadHabits(); });
}
function toggleHabit(id){
  fetch(`/api/habits/${id}/tick`, {method:'POST'}).then(()=> loadHabits());
}
function deleteHabit(id){
  if(!confirm('Delete habit?')) return;
  fetch(`/api/habits/${id}`, {method:'DELETE'}).then(()=> loadHabits());
}
function loadHabits(){
  fetch('/api/habits').then(r=>r.json()).then(list=>{
    const ul = el('habits'); ul.innerHTML='';
    for(const h of list){
      const li = document.createElement('li');
      const left = document.createElement('div');
      left.innerHTML = `<div><b>${h.name}</b></div><div class="small muted">Streak: <span class="streak">${h.streak}</span> day(s)</div>`;
      const right = document.createElement('div');
      right.className='row';
      const tick = document.createElement('button'); tick.textContent='✓'; tick.onclick=()=>toggleHabit(h.id);
      const del = document.createElement('button'); del.className='danger-sm'; del.textContent='Delete'; del.onclick=()=>deleteHabit(h.id);
      right.appendChild(tick); right.appendChild(del);
      li.appendChild(left); li.appendChild(right);
      ul.appendChild(li);
    }
  });
}

/* ---------------- Tasks (To-Do) ---------------- */
function addTask(){
  const title = el('taskTitle').value.trim();
  const due = el('taskDue').value || null;
  if(!title) return;
  fetch('/api/tasks', {
    method:'POST', headers:{'Content-Type':'application/json'},
    body: JSON.stringify({title, due_date: due})
  }).then(()=>{ el('taskTitle').value=''; el('taskDue').value=''; loadTasks(); });
}
function toggleTask(id){
  fetch(`/api/tasks/${id}/toggle`, {method:'POST'}).then(()=> loadTasks());
}
function deleteTask(id){
  if(!confirm('Delete task?')) return;
  fetch(`/api/tasks/${id}`, {method:'DELETE'}).then(()=> loadTasks());
}
function loadTasks(){
  fetch('/api/tasks').then(r=>r.json()).then(list=>{
    const ul = el('tasks'); ul.innerHTML='';
    for(const t of list){
      const li = document.createElement('li');

      const left = document.createElement('div');
      const title = document.createElement('div');
      title.className = 'title' + (t.done ? ' done' : '');
      title.textContent = t.title;
      left.appendChild(title);
      if(t.due_date){
        const due = document.createElement('div');
        due.className='small due';
        due.textContent = 'Due: ' + t.due_date;
        left.appendChild(due);
      }

      const right = document.createElement('div');
      right.className='row';
      const chk = document.createElement('input'); chk.type='checkbox'; chk.className='chk'; chk.checked=!!t.done; chk.onchange=()=>toggleTask(t.id);
      const del = document.createElement('button'); del.className='danger-sm'; del.textContent='Delete'; del.onclick=()=>deleteTask(t.id);
      right.appendChild(chk); right.appendChild(del);

      li.appendChild(left); li.appendChild(right);
      ul.appendChild(li);
    }
  });
}

refreshStats();
</script>
</body></html>
"""

# -----------------------------------------------------------------------------
# API — Home
# -----------------------------------------------------------------------------
@app.get("/")
def home():
    return Response(HTML, mimetype="text/html")

# -----------------------------------------------------------------------------
# API — Pomodoro sessions
# -----------------------------------------------------------------------------
@app.post("/api/session")
def log_session():
    body = request.get_json(silent=True) or {}
    kind = (body.get("kind") or "focus").lower()
    minutes = int(body.get("minutes") or 0)
    if kind not in ("focus","break") or minutes <= 0:
        return jsonify({"ok": False, "error": "bad input"}), 400
    now = dt.datetime.utcnow()
    started = now - dt.timedelta(minutes=minutes)
    with connect() as con, closing(con.cursor()) as cur:
        cur.execute("INSERT INTO sessions(kind,started_at,ended_at,minutes) VALUES(?,?,?,?)",
                    (kind, iso_utc(started), iso_utc(now), minutes))
        con.commit()
    return jsonify({"ok": True})

@app.get("/api/stats")
def stats():
    today = today_str()
    week_start = date_n_days_ago(6)  # inclusive
    with connect() as con, closing(con.cursor()) as cur:
        cur.execute("SELECT kind, SUM(minutes) m, COUNT(*) c FROM sessions "
                    "WHERE substr(ended_at,1,10)=? GROUP BY kind", (today,))
        rows = cur.fetchall()
        t_focus = t_break = c_focus = c_break = 0
        for r in rows:
            if r["kind"]=="focus": t_focus=r["m"] or 0; c_focus=r["c"] or 0
            if r["kind"]=="break":  t_break=r["m"] or 0; c_break=r["c"] or 0

        cur.execute("SELECT SUM(minutes) m FROM sessions WHERE kind='focus' "
                    "AND date(substr(ended_at,1,10)) BETWEEN date(?) AND date(?)",
                    (week_start, today))
        wk_focus = cur.fetchone()["m"] or 0

    return jsonify({
        "today": {"focus_minutes": t_focus, "break_minutes": t_break,
                  "focus": c_focus, "break": c_break},
        "week": {"focus_minutes": wk_focus}
    })

# -----------------------------------------------------------------------------
# API — Habits
# -----------------------------------------------------------------------------
@app.get("/api/habits")
def list_habits():
    with connect() as con, closing(con.cursor()) as cur:
        cur.execute("SELECT id,name,created_at FROM habits ORDER BY id DESC")
        habits = [dict(r) for r in cur.fetchall()]
        for h in habits:
            h["streak"] = calc_streak(con, h["id"])
    return jsonify(habits)

@app.post("/api/habits")
def create_habit():
    body = request.get_json(silent=True) or {}
    name = (body.get("name") or "").strip()
    if not name:
        return jsonify({"ok": False, "error": "name required"}), 400
    with connect() as con, closing(con.cursor()) as cur:
        cur.execute("INSERT INTO habits(name,created_at) VALUES(?,?)", (name, today_str()))
        con.commit()
    return jsonify({"ok": True})

@app.delete("/api/habits/<int:hid>")
def delete_habit(hid):
    with connect() as con, closing(con.cursor()) as cur:
        cur.execute("DELETE FROM habit_logs WHERE habit_id=?", (hid,))
        cur.execute("DELETE FROM habits WHERE id=?", (hid,))
        con.commit()
    return jsonify({"ok": True})

@app.post("/api/habits/<int:hid>/tick")
def tick_habit(hid):
    d = today_str()
    with connect() as con, closing(con.cursor()) as cur:
        cur.execute("INSERT OR IGNORE INTO habit_logs(habit_id,date) VALUES(?,?)", (hid,d))
        con.commit()
    return jsonify({"ok": True})

def calc_streak(con, habit_id: int) -> int:
    """Count consecutive days up to today where habit was ticked."""
    with closing(con.cursor()) as cur:
        cur.execute("SELECT date FROM habit_logs WHERE habit_id=? ORDER BY date DESC", (habit_id,))
        days = [r["date"] for r in cur.fetchall()]
    if not days: return 0
    streak = 0
    curr = dt.datetime.utcnow().date()
    dayset = set(days)
    while curr.isoformat() in dayset:
        streak += 1
        curr -= dt.timedelta(days=1)
    return streak

# -----------------------------------------------------------------------------
# API — Tasks (To-Do)
# -----------------------------------------------------------------------------
@app.get("/api/tasks")
def list_tasks():
    with connect() as con, closing(con.cursor()) as cur:
        cur.execute("""
            SELECT id,title,due_date,done,created_at
            FROM tasks
            ORDER BY done ASC,
                     CASE WHEN due_date IS NULL THEN 1 ELSE 0 END,
                     due_date ASC,
                     id DESC
        """)
        tasks = [dict(r) for r in cur.fetchall()]
    return jsonify(tasks)

@app.post("/api/tasks")
def create_task():
    body = request.get_json(silent=True) or {}
    title = (body.get("title") or "").strip()
    due_date = (body.get("due_date") or None)
    if not title:
        return jsonify({"ok": False, "error": "title required"}), 400
    # validate due_date format if provided
    if due_date:
        try: dt.datetime.strptime(due_date, "%Y-%m-%d")
        except ValueError:
            return jsonify({"ok": False, "error": "bad date"}), 400
    with connect() as con, closing(con.cursor()) as cur:
        cur.execute("INSERT INTO tasks(title,due_date,done,created_at) VALUES(?,?,0,?)",
                    (title, due_date, today_str()))
        con.commit()
    return jsonify({"ok": True})

@app.post("/api/tasks/<int:tid>/toggle")
def toggle_task(tid):
    with connect() as con, closing(con.cursor()) as cur:
        cur.execute("UPDATE tasks SET done = CASE done WHEN 1 THEN 0 ELSE 1 END WHERE id=?", (tid,))
        con.commit()
    return jsonify({"ok": True})

@app.delete("/api/tasks/<int:tid>")
def delete_task(tid):
    with connect() as con, closing(con.cursor()) as cur:
        cur.execute("DELETE FROM tasks WHERE id=?", (tid,))
        con.commit()
    return jsonify({"ok": True})

# -----------------------------------------------------------------------------
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=80)

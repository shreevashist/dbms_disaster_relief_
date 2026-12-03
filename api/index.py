import os, hashlib
from functools import wraps
import mysql.connector
from flask import Flask, request, session, redirect, url_for, render_template_string, flash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-me")

class _Fix:
    """Vercel rewrites every URL to /api/index and the real path is lost, so vercel.json passes it
    as ?__p=/real/path. Put it back into PATH_INFO so Flask routes match."""
    def __init__(self, a): self.a = a
    def __call__(self, env, start):
        from urllib.parse import parse_qsl, urlencode
        pairs = parse_qsl(env.get("QUERY_STRING", ""), keep_blank_values=True)
        orig, rest = None, []
        for k, v in pairs:
            if k == "__p" and orig is None: orig = v
            else: rest.append((k, v))
        if orig is not None:
            env["PATH_INFO"] = "/" + orig.lstrip("/")
            env["QUERY_STRING"] = urlencode(rest)
        elif env.get("PATH_INFO", "").startswith("/api/index"):
            env["PATH_INFO"] = env["PATH_INFO"][len("/api/index"):] or "/"
        return self.a(env, start)
app.wsgi_app = _Fix(app.wsgi_app)

def db():
    # new connection per request (serverless)
    return mysql.connector.connect(
        host=os.environ["DB_HOST"], port=int(os.environ.get("DB_PORT", 3306)),
        user=os.environ["DB_USER"], password=os.environ["DB_PASSWORD"],
        database=os.environ.get("DB_NAME", "disaster_relief"))

def rows(sql, params=(), _retry=True):
    c = db(); cur = c.cursor(dictionary=True)
    try:
        cur.execute(sql, params); out = cur.fetchall()
    except mysql.connector.Error as e:
        c.close()
        if _retry and getattr(e, "errno", None) == 1146:   # tables missing: load schema once, retry
            auto_setup(); return rows(sql, params, False)
        raise
    c.close(); return out

def auto_setup():
    c = db(); cur = c.cursor()
    cur.execute("SHOW TABLES LIKE 'users'")
    if not cur.fetchone():
        path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "schema.sql")
        run_script(cur, open(path, encoding="utf-8").read()); c.commit()
    c.close()

def write(fn):
    """run fn(cursor) in a transaction; flash DB errors (triggers) instead of crashing"""
    c = db(); cur = c.cursor()
    try:
        fn(cur); c.commit(); return True
    except mysql.connector.Error as e:
        c.rollback(); flash(e.msg, "err"); return False
    finally:
        c.close()

def need(*roles):
    def deco(f):
        @wraps(f)
        def w(*a, **k):
            if session.get("role") not in roles:
                return redirect(url_for("login"))
            return f(*a, **k)
        return w
    return deco

BASE = '<!doctype html><html lang="en"><head><meta charset="utf-8">\n<meta name="viewport" content="width=device-width,initial-scale=1"><title>Relief Desk</title>\n<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n<link href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:wght@500;700;800&family=Source+Sans+3:wght@400;600&display=swap" rel="stylesheet">\n<style>\n:root{--paper:#eef3f6;--surface:#f9fbfc;--ink:#0d2438;--mut:#566b7d;--rule:#cfdbe3;--water:#1b6ca8;--deep:#0d2f4f;--amber:#c98100;--ok:#17794a;--bad:#b3261e}\n@media(prefers-color-scheme:dark){:root{--paper:#0b1824;--surface:#10202f;--ink:#e6eef5;--mut:#8ea3b5;--rule:#22384b;--water:#5aa9e0;--deep:#2b6c9e;--amber:#f0a91c;--ok:#4ade80;--bad:#ff8a80}}\n*{box-sizing:border-box}\nbody{margin:0;background:var(--paper);color:var(--ink);font:17px/1.55 "Source Sans 3","Segoe UI",system-ui,sans-serif}\nh1,h2,h3,.brand{font-family:"Bricolage Grotesque","Segoe UI",system-ui,sans-serif;letter-spacing:-.02em;margin:0}\nheader{display:flex;justify-content:space-between;align-items:center;padding:16px clamp(16px,4vw,48px)}\n.brand{display:flex;gap:10px;align-items:center;font-weight:800;font-size:20px}\nheader span{color:var(--mut)}header a{margin-left:16px;color:var(--water);font-weight:600}\nmain{max-width:1080px;margin:0 auto;padding:8px clamp(16px,4vw,48px) 96px}\n.lead{padding:32px 0 8px}.lead h1{font-size:clamp(30px,5vw,52px);font-weight:800;line-height:1.08;max-width:18ch}\n.lead p{color:var(--mut);margin:12px 0 0}\n.gauges{display:flex;flex-wrap:wrap;gap:40px 56px;padding:32px 0 16px}\n.gauge{display:flex;gap:20px;align-items:flex-end}\n.tube{position:relative;width:76px;height:200px;border:2px solid var(--ink);border-radius:10px 10px 38px 38px;overflow:hidden;background:var(--surface)}\n.fill{position:absolute;left:0;right:0;bottom:0;height:var(--h);background:linear-gradient(var(--water),var(--deep));border-top:3px solid color-mix(in srgb,var(--water) 60%,white);animation:rise 1.4s cubic-bezier(.2,.7,.2,1) both}\n.tube::after{content:"";position:absolute;inset:0;pointer-events:none;background:repeating-linear-gradient(to top,transparent 0,transparent calc(25% - 1px),rgba(128,150,170,.55) calc(25% - 1px),rgba(128,150,170,.55) 25%)}\n@keyframes rise{from{height:0}}\n.gauge h3{font-size:22px;font-weight:700;max-width:14ch;line-height:1.2}\n.gauge .pct{font-family:"Bricolage Grotesque",sans-serif;font-size:40px;font-weight:800;line-height:1;margin-top:8px}\n.gauge small{display:block;color:var(--mut);margin-top:6px;font-size:15px}\nsection{margin-top:56px}\nh2{font-size:26px;font-weight:700;padding-bottom:10px;border-bottom:2px solid var(--ink);margin-bottom:8px}\n.two{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:24px 64px}\nul{list-style:none;margin:0;padding:0}\n.bars li{display:grid;grid-template-columns:minmax(84px,130px) 1fr auto;gap:14px;align-items:center;padding:9px 0;border-bottom:1px solid var(--rule)}\n.bars .b{height:10px;background:var(--rule);border-radius:3px;overflow:hidden}.bars .b i{display:block;height:100%;background:var(--water);animation:grow 1s ease-out both}\n@keyframes grow{from{width:0}}\n.bars em{font-style:normal;font-weight:600;text-align:right}\n.stock li{display:grid;grid-template-columns:1fr 120px 48px;gap:14px;align-items:center;padding:10px 0;border-bottom:1px solid var(--rule)}\n.stock .b{height:10px;background:var(--rule);border-radius:3px;overflow:hidden}.stock .b i{display:block;height:100%;background:var(--amber)}\n.stock b{color:var(--amber);text-align:right}.stock span{color:var(--mut)}\n.empty{color:var(--mut);padding:14px 0}\ndetails{border-bottom:1px solid var(--rule)}\nsummary{cursor:pointer;padding:14px 0;font-weight:600;font-size:18px;list-style:none;display:flex;justify-content:space-between}\nsummary::-webkit-details-marker{display:none}summary::after{content:"+";font-size:22px;color:var(--water)}\ndetails[open] summary::after{content:"\\2212"}\nform.f{display:flex;flex-wrap:wrap;gap:12px;align-items:end;padding:4px 0 20px}\nlabel{display:flex;flex-direction:column;font-size:14px;color:var(--mut);gap:4px}\ninput{padding:10px 12px;border:1.5px solid var(--rule);border-radius:6px;background:var(--surface);color:var(--ink);font:inherit;width:150px}\nbutton{padding:11px 20px;border:0;border-radius:999px;background:var(--ink);color:var(--paper);font:inherit;font-weight:600;cursor:pointer}\nbutton:hover{background:var(--water);color:#fff}\na:focus-visible,button:focus-visible,input:focus-visible,summary:focus-visible{outline:3px solid var(--amber);outline-offset:2px}\n.msg{margin:8px 0;padding:12px 16px;border-left:5px solid;background:var(--surface);font-weight:600}\n.msg.ok{border-color:var(--ok);color:var(--ok)}.msg.err{border-color:var(--bad);color:var(--bad)}\n.log li{display:grid;grid-template-columns:150px 1fr auto;gap:16px;padding:14px 0;border-bottom:1px solid var(--rule);align-items:baseline}\n.log time{color:var(--mut)}.log strong{font-size:18px}.log em{font-style:normal;font-weight:700}\n.split{min-height:100vh;display:grid;grid-template-columns:minmax(0,1.1fr) minmax(0,1fr)}\n.pane{background:var(--deep);color:#eaf4fb;padding:clamp(28px,6vw,72px);display:flex;flex-direction:column;justify-content:space-between;position:relative;overflow:hidden}\n.pane h1{font-size:clamp(34px,5vw,58px);font-weight:800;line-height:1.05;max-width:12ch}\n.pane p{max-width:34ch;color:#b9d2e4}.pane svg{position:absolute;left:0;bottom:0;width:100%;height:46%;opacity:.35}\n.pane>*{position:relative}.pane>svg{position:absolute}\n.signin{display:flex;align-items:center;justify-content:center;padding:32px}\n.signin form{display:grid;gap:16px;width:min(340px,100%)}.signin input{width:100%}\n.signin h2{border:0;margin:0 0 4px}\n@media(max-width:760px){.split{grid-template-columns:1fr}.pane{min-height:42vh}.log li{grid-template-columns:1fr auto}.log time{grid-column:1/-1}}\n@media(prefers-reduced-motion:reduce){.fill,.bars .b i{animation:none}}\n</style></head><body>\n{% if session.role %}<header><div class="brand"><svg width="26" height="26" viewBox="0 0 26 26" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><path d="M2 9c3-3 5 3 8 0s5 3 8 0 4 0 6-1M2 17c3-3 5 3 8 0s5 3 8 0 4 0 6-1"/></svg>Relief Desk</div>\n<span>{{session.user}}, {{session.role}}<a href="/logout">Log out</a></span></header>{% endif %}\n<main>{% if session.role %}{% for cat,m in get_flashed_messages(with_categories=true) %}<div class="msg {{cat}}">{{m}}</div>{% endfor %}{% endif %}\n{% block body %}{% endblock %}</main></body></html>'

def page(body, **ctx):
    return render_template_string(BASE.replace("{% block body %}{% endblock %}", body), **ctx)

LOGIN = '</main><div class="split"><div class="pane"><div class="brand">Relief Desk</div>\n<div><h1>Every rupee and every shift, accounted for.</h1><p style="margin-top:16px">Donations, volunteers and supplies for each disaster campaign, in one place.</p></div>\n<svg viewBox="0 0 800 200" preserveAspectRatio="none" fill="#5aa9e0"><path d="M0 80c100-60 200 60 300 0s200 60 300 0 150 40 200 10V200H0z"/><path opacity=".6" d="M0 120c100-50 200 50 300 0s200 50 300 0 150 30 200 5V200H0z"/></svg></div>\n<div class="signin"><form method="post"><h2>Log in</h2>\n{% for cat,m in get_flashed_messages(with_categories=true) %}<div class="msg {{cat}}">{{m}}</div>{% endfor %}\n<label>Username<input name="u" autofocus required></label>\n<label>Password<input name="p" type="password" required></label><button>Log in</button></form></div></div><main style="display:none">'

@app.route("/", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        h = hashlib.sha256(request.form["p"].encode()).hexdigest()
        r = rows("SELECT username, role, ref_id FROM users WHERE username=%s AND password_hash=%s",
                 (request.form["u"], h))
        if r:
            session.update(user=r[0]["username"], role=r[0]["role"], ref=r[0]["ref_id"])
            return redirect(url_for("home"))
        flash("Wrong username or password.", "err")
    return page(LOGIN)

@app.route("/logout")
def logout():
    session.clear(); return redirect(url_for("login"))

@app.route("/home")
def home():
    r = session.get("role")
    if r in ("admin", "coordinator"): return redirect(url_for("staff"))
    if r == "volunteer": return redirect(url_for("volunteer"))
    if r == "donor": return redirect(url_for("donor"))
    return redirect(url_for("login"))

STAFF = '\n<div class="lead"><h1>&#8377;{{\'{:,.0f}\'.format(grand)}} raised across {{camps|length}} campaigns</h1>\n<p>Fill level shows each campaign\'s progress toward its target.</p></div>\n<div class="gauges">{% for c in camps %}<div class="gauge"><div class="tube"><div class="fill" style="--h:{{[c.pct,100]|min}}%"></div></div>\n<div><h3>{{c.name}}</h3><div class="pct">{{c.pct}}%</div><small>&#8377;{{\'{:,.0f}\'.format(c.raised)}} of &#8377;{{\'{:,.0f}\'.format(c.target_amount)}}</small></div></div>{% endfor %}</div>\n<section class="two"><div><h2>Donations by month</h2>{% set mx = (months|map(attribute=\'total\')|map(\'float\')|list + [1])|max %}\n<ul class="bars">{% for m in months %}<li><span>{{m.month}}</span><div class="b"><i style="width:{{(m.total|float/mx*100)|round}}%"></i></div><em>&#8377;{{\'{:,.0f}\'.format(m.total)}}</em></li>{% endfor %}</ul></div>\n<div><h2>Volunteer hours</h2>{% set mh = (vols|map(attribute=\'hours\')|map(\'float\')|list + [1])|max %}\n<ul class="bars">{% for v in vols %}<li><span>{{v.name}}</span><div class="b"><i style="width:{{(v.hours|float/mh*100)|round}}%"></i></div><em>{{v.hours|float}}h</em></li>{% endfor %}</ul></div></section>\n<section><h2>Running low</h2><ul class="stock">{% for s in low %}<li><div><b style="color:var(--ink);text-align:left">{{s.item_name}}</b><br><span>{{s.center}}</span></div>\n<div class="b"><i style="width:{{s.quantity}}%"></i></div><b>{{s.quantity}}</b></li>{% else %}<li class="empty">Every item is above 100 units.</li>{% endfor %}</ul></section>\n<section><h2>Actions</h2>\n<details><summary>Record a donation</summary><form class="f" method="post" action="/donation"><label>Donor ID<input name="d" type="number" required></label><label>Campaign ID<input name="c" type="number" required></label><label>Amount<input name="a" type="number" step="0.01" required></label><button>Record donation</button></form></details>\n<details><summary>Assign a volunteer to a task</summary><form class="f" method="post" action="/assign"><label>Volunteer ID<input name="v" type="number" required></label><label>Task ID<input name="t" type="number" required></label><button>Assign volunteer</button></form></details>\n<details><summary>Distribute supplies</summary><form class="f" method="post" action="/distribute"><label>Center ID<input name="c" type="number" required></label><label>Item ID<input name="i" type="number" required></label><label>Campaign ID<input name="k" type="number" required></label><label>Beneficiary ID<input name="b" type="number" required></label><label>Quantity<input name="q" type="number" required></label><button>Distribute supplies</button></form></details>\n<details><summary>Add a donor</summary><form class="f" method="post" action="/donor/add"><label>Name<input name="n" required></label><label>Email<input name="e" type="email" required></label><label>Phone<input name="p"></label><label>City<input name="y"></label><button>Add donor</button></form></details></section>\n'

@app.route("/staff")
@need("admin", "coordinator")
def staff():
    camps = rows("SELECT name, target_amount, fn_campaign_total(campaign_id) AS raised FROM campaign")
    for c in camps: c["pct"] = round(float(c["raised"]) / float(c["target_amount"]) * 100, 1)
    months = rows("SELECT DATE_FORMAT(donation_date,'%Y-%m') AS month, COUNT(*) AS n, SUM(amount) AS total FROM donation GROUP BY month ORDER BY month")
    vols = rows("SELECT v.name, COUNT(a.assignment_id) AS tasks, fn_volunteer_hours(v.volunteer_id) AS hours FROM volunteer v LEFT JOIN assignment a ON a.volunteer_id=v.volunteer_id GROUP BY v.volunteer_id, v.name ORDER BY hours DESC")
    low = rows("SELECT r.name AS center, s.item_name, i.quantity FROM inventory i JOIN relief_center r ON i.center_id=r.center_id JOIN supply_item s ON i.item_id=s.item_id WHERE i.quantity<100")
    grand = sum(float(c["raised"]) for c in camps)
    return page(STAFF, grand=grand, camps=camps, months=months, vols=vols, low=low)

def act(fn, ok):
    try:
        if write(fn): flash(ok, "ok")
    except (ValueError, KeyError):
        flash("Please fill every field with valid numbers.", "err")
    return redirect(url_for("staff"))

@app.post("/donation")
@need("admin", "coordinator")
def donation():
    f = request.form
    return act(lambda c: c.callproc("sp_add_donation", (int(f["d"]), int(f["c"]), float(f["a"]))), "Donation recorded.")

@app.post("/assign")
@need("admin", "coordinator")
def assign():
    f = request.form
    return act(lambda c: c.execute("INSERT INTO assignment(volunteer_id,task_id) VALUES (%s,%s)", (int(f["v"]), int(f["t"]))), "Volunteer assigned.")

@app.post("/distribute")
@need("admin", "coordinator")
def distribute():
    f = request.form
    return act(lambda c: c.callproc("sp_distribute", tuple(int(f[k]) for k in "cikbq")), "Supplies distributed, stock updated.")

@app.post("/donor/add")
@need("admin", "coordinator")
def add_donor():
    f = request.form
    return act(lambda c: c.execute("INSERT INTO donor(name,email,phone,city) VALUES (%s,%s,%s,%s)", (f["n"], f["e"], f["p"], f["y"])), "Donor added.")

VOL = '<div class="lead"><h1>{{hours|float}} hours given across {{tasks|length}} tasks</h1><p>Your assigned shifts are listed below.</p></div>\n<section><h2>My tasks</h2><ul class="log">{% for t in tasks %}<li><time>{{t.start_dt.strftime(\'%d %b %Y\')}}</time><strong>{{t.title}}</strong><span>{{t.start_dt.strftime(\'%H:%M\')}} to {{t.end_dt.strftime(\'%H:%M\')}}</span></li>\n{% else %}<li class="empty">No tasks assigned yet.</li>{% endfor %}</ul></section>'

@app.route("/volunteer")
@need("volunteer")
def volunteer():
    v = session["ref"]
    tasks = rows("SELECT t.title, t.start_dt, t.end_dt FROM assignment a JOIN task t ON a.task_id=t.task_id WHERE a.volunteer_id=%s", (v,))
    hours = rows("SELECT fn_volunteer_hours(%s) AS h", (v,))[0]["h"]
    return page(VOL, tasks=tasks, hours=hours)

DON = '<div class="lead"><h1>&#8377;{{\'{:,.0f}\'.format(ds|sum(attribute=\'amount\'))}} donated across {{ds|length}} gifts</h1><p>Thank you. This is every donation made under your account.</p></div>\n<section><h2>My donations</h2><ul class="log">{% for d in ds %}<li><time>{{d.donation_date.strftime(\'%d %b %Y\')}}</time><strong>{{d.campaign}}</strong><em>&#8377;{{\'{:,.0f}\'.format(d.amount)}}</em></li>\n{% else %}<li class="empty">No donations yet.</li>{% endfor %}</ul></section>'

@app.route("/donor")
@need("donor")
def donor():
    ds = rows("SELECT c.name AS campaign, d.amount, d.donation_date FROM donation d JOIN campaign c ON d.campaign_id=c.campaign_id WHERE d.donor_id=%s", (session["ref"],))
    return page(DON, ds=ds)


def run_script(cur, text):
    """run a .sql file that uses DELIMITER (functions, triggers); returns list of errors"""
    delim, buf, errs = ";", [], []
    def flush():
        stmt = "\n".join(buf).strip(); buf.clear()
        if stmt:
            try: cur.execute(stmt)
            except mysql.connector.Error as e: errs.append(f"{e.msg} | {stmt[:60]}")
    for line in text.splitlines():
        if line.strip().upper().startswith("DELIMITER "):
            delim = line.split()[1]; continue
        if not buf and (not line.strip() or line.strip().startswith("--")): continue
        if line.rstrip().endswith(delim):
            buf.append(line.rstrip()[:-len(delim)]); flush()
        else:
            buf.append(line)
    flush()
    return errs

@app.route("/setup")
def setup():
    """one-time: loads schema.sql into the connected database. Needs ?key=<SECRET_KEY>"""
    if request.args.get("key") != app.secret_key or app.secret_key == "change-me":
        return "Forbidden", 403
    c = db(); cur = c.cursor()
    if request.args.get("force") == "1":
        reset_db(cur)
    cur.execute("SHOW TABLES LIKE 'users'")
    if cur.fetchone():
        c.close(); return "Database already set up. Nothing changed."
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "schema.sql")
    errs = run_script(cur, open(path, encoding="utf-8").read()); c.commit(); c.close()
    return "Setup finished with no errors." if not errs else "Finished with errors:\n" + "\n".join(errs), 200, {"Content-Type": "text/plain"}


@app.route("/health")
def health():
    """shows what is wrong with the database connection. Needs ?key=<SECRET_KEY>"""
    if request.args.get("key") != app.secret_key or app.secret_key == "change-me":
        return "Forbidden", 403
    out = []
    for k in ("DB_HOST", "DB_PORT", "DB_USER", "DB_PASSWORD", "DB_NAME", "SECRET_KEY"):
        out.append(f"{k}: {'set' if os.environ.get(k) else 'MISSING'}")
    try:
        c = db(); cur = c.cursor()
        cur.execute("SELECT DATABASE()"); out.append("connected to: " + str(cur.fetchone()[0]))
        cur.execute("SHOW TABLES"); out.append("tables: " + ", ".join(r[0] for r in cur.fetchall()))
        for obj in ("FUNCTION", "PROCEDURE"):
            cur.execute(f"SHOW {obj} STATUS WHERE Db = DATABASE()"); out.append(obj.lower() + "s: " + ", ".join(r[1] for r in cur.fetchall()))
        c.close()
    except Exception as e:
        out.append(f"ERROR {type(e).__name__}: {e}")
    return "\n".join(out), 200, {"Content-Type": "text/plain"}

@app.errorhandler(Exception)
def oops(e):
    from werkzeug.exceptions import HTTPException
    if isinstance(e, HTTPException): return e
    return f"Something went wrong: {type(e).__name__}: {e}", 500, {"Content-Type": "text/plain"}


def reset_db(cur):
    """/setup?force=1 : wipe this app's tables and objects so setup can start clean"""
    cur.execute("SET FOREIGN_KEY_CHECKS=0")
    cur.execute("SHOW TABLES"); 
    for (t,) in cur.fetchall(): cur.execute(f"DROP TABLE IF EXISTS `{t}`")
    for f in ("fn_campaign_total", "fn_volunteer_hours"): cur.execute(f"DROP FUNCTION IF EXISTS {f}")
    for f in ("sp_add_donation", "sp_distribute"): cur.execute(f"DROP PROCEDURE IF EXISTS {f}")
    cur.execute("SET FOREIGN_KEY_CHECKS=1")
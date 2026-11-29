import os, sqlite3, secrets
from pathlib import Path
from flask import Flask, request, session, redirect, url_for, render_template, g, flash, abort
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
app=Flask(__name__)
BASE=Path(__file__).parent
app.config.update(SECRET_KEY=os.getenv('SECRET_KEY') or secrets.token_hex(32), MAX_CONTENT_LENGTH=3*1024*1024)
DB=Path(os.getenv('BPP_DB',str(BASE/'blog.db')))
UPLOAD=BASE/'static'/'uploads'; UPLOAD.mkdir(parents=True,exist_ok=True)
def db():
    if 'db' not in g:
        g.db=sqlite3.connect(DB); g.db.row_factory=sqlite3.Row; g.db.execute('PRAGMA foreign_keys=ON')
    return g.db
def rows(sql,args=()): return db().execute(sql,args).fetchall()
def one(sql,args=()): return db().execute(sql,args).fetchone()
@app.teardown_appcontext
def close(e):
    if 'db' in g: g.db.close()
def init():
    db().executescript('''CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT NOT NULL, username TEXT UNIQUE, email TEXT UNIQUE, password TEXT, role TEXT DEFAULT 'author', active INTEGER DEFAULT 1, bio TEXT DEFAULT '', image TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS terms(id INTEGER PRIMARY KEY, kind TEXT, name TEXT, UNIQUE(kind,name));
CREATE TABLE IF NOT EXISTS posts(id INTEGER PRIMARY KEY, author INTEGER REFERENCES users(id) ON DELETE CASCADE, title TEXT, content TEXT, image TEXT, category INTEGER REFERENCES terms(id) ON DELETE SET NULL, status TEXT DEFAULT 'draft', created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS post_tags(post INTEGER REFERENCES posts(id) ON DELETE CASCADE, tag INTEGER REFERENCES terms(id) ON DELETE CASCADE, PRIMARY KEY(post,tag));
CREATE TABLE IF NOT EXISTS comments(id INTEGER PRIMARY KEY, post INTEGER REFERENCES posts(id) ON DELETE CASCADE, author INTEGER REFERENCES users(id) ON DELETE CASCADE, content TEXT, hidden INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS likes(post INTEGER REFERENCES posts(id) ON DELETE CASCADE, user INTEGER REFERENCES users(id) ON DELETE CASCADE, PRIMARY KEY(post,user));
CREATE TABLE IF NOT EXISTS follows(author INTEGER REFERENCES users(id) ON DELETE CASCADE, user INTEGER REFERENCES users(id) ON DELETE CASCADE, PRIMARY KEY(author,user));
CREATE TABLE IF NOT EXISTS logs(id INTEGER PRIMARY KEY, actor TEXT, action TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP);''')
    if not one('SELECT id FROM users'):
        for name,role in [('admin','admin'),('writer','author'),('reader','author')]:
            db().execute('INSERT INTO users(name,username,email,password,role) VALUES(?,?,?,?,?)',(name.title(),name,name+'@example.test',generate_password_hash(os.getenv('BPP_DEMO_PASSWORD', 'Demo1234!')),role))
        db().execute("INSERT INTO terms(kind,name) VALUES('category','Technology'),('tag','Python')")
        db().execute("INSERT INTO posts(author,title,content,image,category,status) VALUES(2,'The art of paying attention','In a world that moves quickly, noticing the little things can change the way we see everything. Take a moment to slow down, stay curious and find inspiration in the everyday.','','1','published')")
        db().execute('INSERT INTO post_tags VALUES(1,2)')
    db().execute("UPDATE posts SET title=?, content=? WHERE title=? AND content=?", ('The art of paying attention', 'In a world that moves quickly, noticing the little things can change the way we see everything. Take a moment to slow down, stay curious and find inspiration in the everyday.', 'Welcome to BPP', 'A place to share ideas and discover new stories.'))
    db().commit()
@app.before_request
def before():
    g.user=one('SELECT * FROM users WHERE id=? AND active=1',(session.get('uid'),))
    if request.method=='POST' and (not session.get('csrf') or request.form.get('csrf')!=session['csrf']): abort(400)
    session.setdefault('csrf',secrets.token_hex(24))
def require(admin=False):
    if not g.user: abort(403)
    if admin and g.user['role']!='admin': abort(403)
    return g.user['id']
def log(action):
    db().execute('INSERT INTO logs(actor,action) VALUES(?,?)',(g.user['username'] if g.user else 'guest',action)); db().commit()
def upload(field,old=''):
    f=request.files.get(field)
    if not f or not f.filename: return old
    ext=Path(secure_filename(f.filename)).suffix.lower()
    if ext not in ('.png','.jpg','.jpeg','.gif','.webp'): abort(400,'Unsupported image type')
    name=secrets.token_hex(16)+ext; f.save(UPLOAD/name); return name
def post(pid,public=False):
    p=one('SELECT p.*,u.name,u.username FROM posts p JOIN users u ON p.author=u.id WHERE p.id=?',(pid,))
    if not p or (public and p['status']!='published'): abort(404)
    return p
def owner(pid):
    uid=require(); p=post(pid)
    if p['author']!=uid: abort(403)
    return p
@app.route('/')
def home():
    q=request.args.get('q','').strip(); s='%'+q+'%'
    ps=rows("SELECT DISTINCT p.*,u.name FROM posts p JOIN users u ON u.id=p.author LEFT JOIN post_tags pt ON pt.post=p.id LEFT JOIN terms t ON t.id=pt.tag LEFT JOIN terms c ON c.id=p.category WHERE p.status='published' AND (p.title LIKE ? OR p.content LIKE ? OR u.name LIKE ? OR u.username LIKE ? OR t.name LIKE ? OR c.name LIKE ?) ORDER BY p.id DESC",(s,)*6)
    return render_template('page.html',mode='home',posts=ps,q=q)
@app.route('/auth/<mode>',methods=['GET','POST'])
def auth(mode):
    if mode not in ('login','register'): abort(404)
    if request.method=='POST':
        f=request.form; username=f.get('username','').strip(); password=f.get('password','')
        if mode=='register':
            if not all([username,password,f.get('name','').strip(),f.get('email','').strip()]) or len(password)<8: flash('Complete all fields; password needs 8 characters.')
            else:
                try:
                    db().execute('INSERT INTO users(name,username,email,password) VALUES(?,?,?,?)',(f['name'].strip(),username,f['email'].strip(),generate_password_hash(password))); log('Account registered'); return redirect(url_for('auth',mode='login'))
                except sqlite3.IntegrityError: flash('Username or email already exists.')
        else:
            u=one('SELECT * FROM users WHERE (username=? OR email=?) AND active=1',(username,username))
            if u and check_password_hash(u['password'],password): session.clear(); session['uid']=u['id']; return redirect('/')
            flash('Invalid credentials or inactive account.')
    return render_template('page.html',mode=mode)
@app.post('/logout')
def logout(): session.clear(); return redirect('/')
@app.route('/dashboard')
def dashboard(): return render_template('page.html',mode='dashboard',posts=rows('SELECT * FROM posts WHERE author=? ORDER BY id DESC',(require(),)))
@app.route('/editor',defaults={'pid':None},methods=['GET','POST'])
@app.route('/editor/<int:pid>',methods=['GET','POST'])
def editor(pid):
    uid=require(); p=owner(pid) if pid else None
    if request.method=='POST':
        f=request.form; title=f.get('title','').strip(); content=f.get('content','').strip()
        if not title or not content: flash('Title and content are required.')
        else:
            category=f.get('category') or None
            if category and not one("SELECT id FROM terms WHERE id=? AND kind='category'",(category,)): abort(400)
            tags=request.form.getlist('tags')
            if any(not one("SELECT id FROM terms WHERE id=? AND kind='tag'",(t,)) for t in tags): abort(400)
            image=upload('image',p['image'] if p else ''); status=p['status'] if p else ('published' if f.get('action')=='publish' else 'draft')
            if p: db().execute('UPDATE posts SET title=?,content=?,image=?,category=?,status=? WHERE id=?',(title,content,image,category,status,pid))
            else: pid=db().execute('INSERT INTO posts(author,title,content,image,category,status) VALUES(?,?,?,?,?,?)',(uid,title,content,image,category,status)).lastrowid
            db().execute('DELETE FROM post_tags WHERE post=?',(pid,)); db().executemany('INSERT INTO post_tags VALUES(?,?)',[(pid,t) for t in set(tags)]); log('Saved '+status+' post '+str(pid)); flash('Post saved.'); return redirect('/dashboard')
    return render_template('page.html',mode='editor',p=p,terms=rows('SELECT * FROM terms'),selected=[str(r['tag']) for r in rows('SELECT tag FROM post_tags WHERE post=?',(pid,))])
@app.post('/post/<int:pid>/<action>')
def post_action(pid,action):
    uid=require()
    if action in ('delete','publish'):
        owner(pid)
        if action=='delete': db().execute('DELETE FROM posts WHERE id=?',(pid,))
        else: db().execute("UPDATE posts SET status='published' WHERE id=?",(pid,))
        log(action+' post '+str(pid)); return redirect('/dashboard')
    post(pid,True)
    if action=='like':
        if one('SELECT 1 FROM likes WHERE post=? AND user=?',(pid,uid)): db().execute('DELETE FROM likes WHERE post=? AND user=?',(pid,uid))
        else: db().execute('INSERT INTO likes VALUES(?,?)',(pid,uid))
    elif action=='comment':
        content=request.form.get('content','').strip()
        if not content: flash('Comment cannot be empty.'); return redirect(url_for('view',pid=pid))
        db().execute('INSERT INTO comments(post,author,content) VALUES(?,?,?)',(pid,uid,content))
    else: abort(404)
    log(action+' post '+str(pid)); return redirect(url_for('view',pid=pid))
@app.route('/post/<int:pid>')
def view(pid):
    p=post(pid,True); manage=g.user and (g.user['id']==p['author'] or g.user['role']=='admin')
    return render_template('page.html',mode='post',p=p,manage=manage,comments=rows('SELECT c.*,u.name FROM comments c JOIN users u ON c.author=u.id WHERE c.post=? AND (c.hidden=0 OR ?)',(pid,bool(manage))),likes=one('SELECT count(*) n FROM likes WHERE post=?',(pid,))['n'],tags=rows('SELECT t.name FROM terms t JOIN post_tags pt ON t.id=pt.tag WHERE pt.post=?',(pid,)))
@app.post('/comment/<int:cid>/<action>')
def moderate(cid,action):
    uid=require(); c=one('SELECT c.*,p.author owner FROM comments c JOIN posts p ON c.post=p.id WHERE c.id=?',(cid,))
    if not c: abort(404)
    if uid!=c['owner'] and g.user['role']!='admin': abort(403)
    if action=='delete': db().execute('DELETE FROM comments WHERE id=?',(cid,))
    elif action=='hide': db().execute('UPDATE comments SET hidden=1-hidden WHERE id=?',(cid,))
    else: abort(404)
    log('Moderated comment '+str(cid)); return redirect(url_for('view',pid=c['post']))
@app.route('/profile/<int:uid>',methods=['GET','POST'])
def profile(uid):
    u=one('SELECT * FROM users WHERE id=? AND active=1',(uid,))
    if not u: abort(404)
    if request.method=='POST':
        me=require()
        if request.form.get('action')=='change_password':
            if me!=uid: abort(403)
            current=request.form.get('current_password','')
            new=request.form.get('new_password','')
            confirm=request.form.get('confirm_password','')
            if not check_password_hash(u['password'],current): flash('Current password is incorrect.')
            elif len(new)<8: flash('New password must contain at least 8 characters.')
            elif new!=confirm: flash('New passwords do not match.')
            elif new==current: flash('Choose a different password.')
            else:
                db().execute('UPDATE users SET password=? WHERE id=?',(generate_password_hash(new),uid))
                log('Password changed'); session['csrf']=secrets.token_hex(24); flash('Password changed successfully.')
            return redirect(url_for('profile',uid=uid))
        if request.form.get('action')=='follow':
            if me==uid: abort(400)
            if one('SELECT 1 FROM follows WHERE author=? AND user=?',(uid,me)): db().execute('DELETE FROM follows WHERE author=? AND user=?',(uid,me))
            else: db().execute('INSERT INTO follows VALUES(?,?)',(uid,me))
        else:
            if me!=uid: abort(403)
            name=request.form.get('name','').strip()
            if not name: abort(400,'Name required')
            db().execute('UPDATE users SET name=?,bio=?,image=? WHERE id=?',(name,request.form.get('bio',''),upload('image',u['image']),uid))
        log('Profile/follow updated'); return redirect(url_for('profile',uid=uid))
    return render_template('page.html',mode='profile',u=u,posts=rows("SELECT * FROM posts WHERE author=? AND status='published'",(uid,)),following=rows('SELECT u.id,u.name FROM follows f JOIN users u ON f.author=u.id WHERE f.user=?',(uid,)))
@app.route('/admin',methods=['GET','POST'])
def admin():
    uid=require(True)
    if request.method=='POST':
        f=request.form; action=f.get('action'); target=f.get('id')
        try:
            if action in ('activate','deactivate','remove'):
                if str(uid)==target: abort(400,'Cannot modify your own admin account')
                if action=='remove': db().execute('DELETE FROM users WHERE id=?',(target,))
                else: db().execute('UPDATE users SET active=? WHERE id=?',(int(action=='activate'),target))
            elif action in ('add','rename','remove_term'):
                if action=='remove_term': db().execute('DELETE FROM terms WHERE id=?',(target,))
                else:
                    name=f.get('name','').strip(); kind=f.get('kind')
                    if not name: abort(400,'Name required')
                    if action=='add':
                        if kind not in ('category','tag'): abort(400)
                        db().execute('INSERT INTO terms(kind,name) VALUES(?,?)',(kind,name))
                    else: db().execute('UPDATE terms SET name=? WHERE id=?',(name,target))
            else: abort(400)
            log('Admin '+action); flash('Action completed.')
        except sqlite3.IntegrityError: db().rollback(); flash('Name already exists.')
        return redirect('/admin')
    return render_template('page.html',mode='admin',users=rows('SELECT * FROM users'),terms=rows('SELECT * FROM terms'),logs=rows('SELECT * FROM logs ORDER BY id DESC LIMIT 100'),comments=rows('SELECT * FROM comments ORDER BY id DESC'),counts={t:one('SELECT count(*) n FROM '+t)['n'] for t in ('users','posts','comments','likes','follows')})
with app.app_context(): init()
if __name__=='__main__': app.run(host='127.0.0.1',port=5000)

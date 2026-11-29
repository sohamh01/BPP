# Blog Publishing Platform (BPP)
Academic prototype using Flask, Jinja, HTML/CSS/JS and SQLite. Python 3.10+.

## Windows setup
Open this folder in VS Code. In its terminal run:
```
py -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe app.py
```
Open http://127.0.0.1:5000. Database and sample records are created automatically.
Demo accounts: writer, reader, admin; all use `Demo1234!`. These are public demo credentials; do not expose this prototype to the internet unchanged.

## Demonstration
1. Login as writer. Create a draft with title, content, category, tag and optional image. Edit it, publish it and view it on Explore. Create and delete a second draft.
2. Logout and login as reader. Search by title, author, keyword or tag. Open the post, like it, add a comment, follow the author via their profile, and edit your own profile.
3. Login as writer. Hide/show and delete comments on your own post.
4. Login as admin. Add, rename and remove a category and tag. Register a disposable account and deactivate, activate and remove it. View counts, comments and activity logs.
5. Verify drafts are absent from public search and that another user cannot edit a writer's post. Restart the server and verify saved data persists.

## DFD mapping
D1: users, follows. D2: posts, comments, likes. D3: terms, post_tags. D4: logs. All are logical stores in one relational SQLite database.

## Scope and limitations
All 15 numbered SRS features have code paths. Email delivery, production HTTPS, scheduled backups, formal performance/availability testing and multi-image posts are not implemented. Image upload checks extension and request size, not actual file content. Local academic demo only. Reports are counts and recent activity, not date-filtered exports. SQLite replaces the example MySQL/PostgreSQL server. Registration and login are included despite being optional. Browser testing is still required.

## GitHub submission
Create a new empty public repository named BPP on GitHub. From this folder:
```
git init
git add .
git commit -m "Initial BPP prototype"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/BPP.git
git push -u origin main
```
Replace YOUR_USERNAME with your actual username. Copy the repository URL into BPP.txt and submit that text file. GitHub stores source code; GitHub Pages cannot execute Flask. Run locally for the demonstration.

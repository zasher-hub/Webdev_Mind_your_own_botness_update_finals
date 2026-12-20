// Mind Your Botness - frontend logic (talks to the FastAPI backend)
const TOKEN_KEY = "myb_token";   // sessionStorage: closing the tab logs you out
const token = () => sessionStorage.getItem(TOKEN_KEY);

async function api(path, method = "GET", body) {
    const headers = { "Content-Type": "application/json" };
    if (token()) headers["Authorization"] = "Bearer " + token();
    const res = await fetch("/api" + path, { method, headers, body: body ? JSON.stringify(body) : undefined });
    const data = await res.json().catch(() => ({}));
    if (res.status === 401 && token()) { logout(); return; }
    if (!res.ok) {
        const d = data.detail;
        throw new Error(Array.isArray(d) ? d.map(e => e.loc.slice(-1) + ": " + e.msg).join(", ") : d || "Something went wrong");
    }
    return data;
}

function showMsg(text, good) {
    const el = document.getElementById("msg");
    if (el) { el.textContent = text; el.className = "msg" + (good ? " ok" : ""); }
}

function requireLogin() {
    if (!token()) { window.location.href = "index.html"; return false; }
    return true;
}

function logout() {
    sessionStorage.removeItem(TOKEN_KEY);
    window.location.href = "index.html";
}

async function login() {
    try {
        const data = await api("/login", "POST", {
            username: document.getElementById("username").value.trim(),
            password: document.getElementById("password").value
        });
        sessionStorage.setItem(TOKEN_KEY, data.token);
        window.location.href = "feed.html";
    } catch (e) { showMsg(e.message); }
}

async function signup() {
    try {
        const data = await api("/signup", "POST", {
            username: document.getElementById("username").value.trim(),
            email: document.getElementById("email").value.trim(),
            password: document.getElementById("password").value
        });
        sessionStorage.setItem(TOKEN_KEY, data.token);
        window.location.href = "feed.html";
    } catch (e) { showMsg(e.message); }
}

// ----- feed -----
async function loadPosts() {
    try {
        const posts = await api("/posts");
        const box = document.getElementById("posts");
        box.innerHTML = "";
        posts.forEach(p => {
            const div = document.createElement("div");
            div.className = "post";
            const h = document.createElement("h3"); h.textContent = p.username;       // textContent = XSS-safe
            const t = document.createElement("p"); t.textContent = p.content;
            const m = document.createElement("div"); m.className = "meta";
            m.textContent = new Date(p.created).toLocaleString();
            const like = document.createElement("button");
            like.className = "small" + (p.liked ? " liked" : "");
            like.textContent = (p.liked ? "Liked " : "Like ") + p.likes;
            like.onclick = async () => { await api("/posts/" + p.id + "/like", "POST"); loadPosts(); };
            div.append(h, t, m, like);
            if (p.can_delete) {
                const del = document.createElement("button");
                del.className = "small danger"; del.textContent = "Delete";
                del.onclick = async () => {
                    try { await api("/posts/" + p.id, "DELETE"); loadPosts(); } catch (e) { showMsg(e.message); }
                };
                div.append(del);
            }
            box.append(div);
        });
    } catch (e) { showMsg(e.message); }
}

async function createPost() {
    const box = document.getElementById("postText");
    if (box.value.trim() === "") { showMsg("Please write something first."); return; }
    try {
        await api("/posts", "POST", { content: box.value });
        box.value = ""; showMsg(""); loadPosts();
    } catch (e) { showMsg(e.message); }
}

// ----- profile -----
async function loadProfile() {
    try {
        const u = await api("/me");
        document.getElementById("pUser").textContent = u.username;
        document.getElementById("pEmail").textContent = u.email;
        document.getElementById("pRole").textContent = u.role;
        document.getElementById("bio").value = u.bio;
        if (u.role === "admin") { document.getElementById("adminBox").style.display = "block"; loadUsers(); }
    } catch (e) { showMsg(e.message); }
}

async function saveBio() {
    try {
        await api("/me", "PUT", { bio: document.getElementById("bio").value });
        showMsg("Bio saved!", true);
    } catch (e) { showMsg(e.message); }
}

async function deleteAccount() {
    if (!confirm("Delete your account and all your posts? This cannot be undone.")) return;
    try { await api("/me", "DELETE"); logout(); } catch (e) { showMsg(e.message); }
}

async function loadUsers() {
    const users = await api("/admin/users");
    const body = document.getElementById("userRows");
    body.innerHTML = "";
    users.forEach(u => {
        const tr = document.createElement("tr");
        [u.username, u.email, u.role].forEach(v => { const td = document.createElement("td"); td.textContent = v; tr.append(td); });
        const td = document.createElement("td");
        if (u.role !== "admin") {
            const b = document.createElement("button");
            b.className = "small danger"; b.textContent = "Delete";
            b.onclick = async () => {
                if (confirm("Delete user " + u.username + "?")) { await api("/admin/users/" + u.id, "DELETE"); loadUsers(); }
            };
            td.append(b);
        }
        tr.append(td); body.append(tr);
    });
}

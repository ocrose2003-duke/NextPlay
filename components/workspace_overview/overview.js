const escape = value => String(value ?? "").replace(/[&<>"']/g, char => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
}[char]));

const arrow = direction => '<span class="arrow" aria-hidden="true">' + direction + '</span>';
const views = {
    overview: "Overview", experiences: "My experiences", skills: "Skill inventory",
    saved: "Saved careers", actions: "Action plan", identity: "Edit my identity",
};

function action(label, kind, classes, direction = "↗", extra = "") {
    return `<button type="button" class="${classes}" data-action="${kind}" ${extra}>${escape(label)}${direction ? arrow(direction) : ""}</button>`;
}

function masthead(data) {
    return `<header class="masthead"><div class="frame masthead-inner">
        ${data.interactive ? `<button type="button" class="wordmark home-wordmark" data-action="home"
            aria-label="NextPlay home">nextplay <span class="wordmark-arrow" aria-hidden="true"></span></button>` :
            `<span class="wordmark">nextplay <span class="wordmark-arrow" aria-hidden="true"></span></span>`}
        <span class="mono masthead-title">My workspace <span aria-hidden="true">/</span> ${escape(views[data.view || "overview"])}</span>
    </div></header>`;
}

function playerRail({athlete, image, interactive, view}) {
    const nav = Object.entries(views).filter(([key]) => key !== "identity").map(([key, label]) => {
        const current = (view || "overview") === key;
        if (interactive) return `<li>${action(label, key, "workspace-nav-link", current ? "→" : "",
            current ? 'aria-current="page"' : "")}</li>`;
        return current ? `<li><a href="#workspace-title" aria-current="page">${label}${arrow("→")}</a></li>` :
            `<li><span aria-disabled="true">${label}</span></li>`;
    }).join("");
    return `<aside class="profile-rail" aria-label="Profile and workspace navigation">
        <section class="player" aria-label="Athlete profile">
            <p class="mono player-kicker">The player</p>
            ${image ? `<img class="portrait ${interactive ? "" : "demo-portrait"}" src="${escape(image)}" alt="" width="1024" height="1536">` :
                `<div class="portrait initials" aria-hidden="true"><span class="display">${escape(athlete.initials || "NP")}</span></div>`}
            <div class="player-info">
                <h2 class="display player-name">${escape(athlete.name)}</h2>
                ${athlete.status ? `<p class="player-status">${escape(athlete.status)}</p>` : ""}
                <dl class="player-facts">
                    <div><dt class="mono">Sport</dt><dd>${escape(athlete.sport || "Not added")}</dd></div>
                    <div><dt class="mono">Education</dt><dd>${escape(athlete.education || "Not added")}</dd></div>
                </dl>
                ${action("Edit my identity", "identity", "identity-button", "↗", view === "identity" ? 'aria-current="page"' : "")}
            </div>
        </section>
        <nav class="workspace-nav" aria-label="My workspace"><ul>${nav}</ul></nav>
        ${interactive && view !== "overview" ? action("Back to career discovery", "careers", "workspace-return", "→") : ""}
    </aside>`;
}

function footer(data) {
    return `<footer class="frame footer"><div><span class="mono">NextPlay / My workspace</span>
        <span>${data.interactive ? "Saved in this session only" : "Illustrative profile"}</span></div></footer>`;
}

function heading(kicker, title, description) {
    return `<header class="chapter view-heading">
        <p class="mono chapter-kicker">${escape(kicker)}</p>
        <h1 class="display" id="workspace-title" tabindex="-1">${escape(title)}</h1>
        <p>${escape(description)}</p>
    </header>`;
}

function careerRow(role, index, full = false) {
    const status = role.status || "Explored occupation";
    return `<li class="radar-row"${!full && index >= 3 ? " data-extra hidden" : ""}>
        <details>
            <summary>
                <span class="radar-title">${escape(role.title)}<small>${escape(status)}</small></span>
                ${arrow("↗")}
            </summary>
            <div class="career-record">
                <p>${escape(role.description)}</p>
                ${full ? `<dl class="career-facts">
                    <div><dt>Typical education</dt><dd>${escape(role.typicalEducation || "Unavailable")}</dd></div>
                    <div><dt>Typical experience</dt><dd>${escape(role.typicalExperience || "Unavailable")}</dd></div>
                </dl>
                ${role.tasks?.length ? `<h3>Typical tasks</h3><ul>${role.tasks.map(task => `<li>${escape(task)}</li>`).join("")}</ul>` : ""}
                <div class="saved-actions">
                    ${role.canRevisit ? action("Open in Career Discovery", "revisit-career", "quiet-action", "→", `data-id="${role.id}"`) : ""}
                    ${action("Remove saved career", "remove-career", "quiet-action remove", "", `data-id="${role.id}"`)}
                </div>` : ""}
            </div>
        </details>
    </li>`;
}

function overview(data) {
    const {metrics, radar, interactive} = data;
    const move = data.next ?? {
        heading: "Build on what you’ve started.",
        detail: "Add an experience to uncover more skills you can take into your next career.",
        label: "Add experience", destination: "experience",
    };
    return `
        <header class="chapter">
            <p class="mono chapter-kicker">The next chapter</p>
            <h1 class="display" id="workspace-title" tabindex="-1">The game changes.<br>Your skills don’t.</h1>
        </header>
        <section class="next-move" aria-labelledby="next-move-title">
            <div><p class="mono">Your next move</p><h2 id="next-move-title">${escape(move.heading)}</h2>
                <p>${escape(move.detail)}</p></div>
            ${action(move.label, move.destination, "move-button")}
        </section>
        <dl class="metrics" aria-label="Your progress">
            ${metrics.map(({label, count, view}) => `
                <div>
                    <dt>${interactive ? action(label, view, "metric-label", "", `aria-label="${count} ${escape(label.toLowerCase())}"`) : escape(label)}</dt>
                    <dd class="display">${escape(String(count).padStart(2, "0"))}</dd>
                </div>`).join("")}
        </dl>
        <section class="radar" aria-labelledby="radar-title">
            <div class="radar-header">
                <h2 id="radar-title" class="display">On your radar.</h2>
                ${interactive ? action("View all careers", "saved", "radar-toggle") :
                    `<button type="button" class="radar-toggle" data-action="radar" aria-expanded="false"
                        aria-controls="radar-careers">View all careers${arrow("↗")}</button>`}
            </div>
            ${radar.length ? `<ul id="radar-careers" class="radar-careers">${radar.map((role, index) => careerRow(role, index)).join("")}</ul>` :
                `<p class="workspace-empty">Careers you save in Discovery will appear here.</p>`}
        </section>
        ${action("Continue career discovery", "careers", "continue-button", "→")}`;
}

function experienceForm(categories, entry = null) {
    return `<form class="workspace-form" data-form="${entry ? "edit-experience" : "add-experience"}"${entry ? ` data-id="${entry.id}"` : ""}>
        <label>Category<select name="category">${categories.map(category =>
            `<option${entry?.category === category ? " selected" : ""}>${escape(category)}</option>`).join("")}</select></label>
        <label>${entry ? "Experience" : "What did you do?"}
            <textarea name="text" maxlength="1200" rows="4" required>${escape(entry?.text)}</textarea>
        </label>
        <button class="blue-action" type="submit">${entry ? "Save changes" : "Add experience"}${arrow("→")}</button>
    </form>`;
}

function experiencesView(data) {
    const entries = data.categories.map(category => {
        const matches = data.experiences.filter(item => item.category === category);
        return matches.length ? `<section class="experience-section"><h2 class="display">${escape(category)}</h2>
            ${matches.map(item => `<article class="experience-entry">
                ${item.context ? `<p class="mono entry-context">${escape(item.context)}</p>` : ""}
                <p class="entry-quote">${escape(item.text)}</p>
                <details class="record-edit"><summary>Edit experience</summary>
                    ${experienceForm(data.categories, item)}
                    ${action("Remove experience", "remove-experience", "quiet-action remove", "", `data-id="${item.id}"`)}
                </details>
            </article>`).join("")}</section>` : "";
    }).join("");
    return `${heading("Your evidence", "My experiences.", "Record what you did in sport, school, work, and beyond.")}
        ${data.pending ? `<div class="view-note"><p>Your changes are saved. Career Discovery is still using your last reviewed profile.</p>
            ${action("Review and refresh", "review", "quiet-action", "→")}</div>` : ""}
        <div class="experience-layout">
            <div class="experience-log">${entries || '<p class="workspace-empty">Add an action or event that shows what you did.</p>'}</div>
            <section class="experience-compose"><h2>Add an experience</h2>
                ${experienceForm(data.categories)}
                <div class="compose-links">
                    ${action("Use guided athletic prompts", "guided-experience", "quiet-action", "→")}
                    ${action("Import from a résumé", "resume", "quiet-action", "↗")}
                </div>
            </section>
        </div>`;
}

function skillsView(data) {
    return `${heading("Evidence you’ve confirmed", "Skill inventory.", "See the transferable skills you confirmed and the experiences behind them.")}
        <div class="view-toolbar">${action(data.pending ? "Review and refresh" : "Revisit skill review", "review", "blue-action", "→")}
            ${data.suggestedCount ? `<p>${data.suggestedCount} AI-suggested ${data.suggestedCount === 1 ? "skill is" : "skills are"} awaiting confirmation.</p>` : ""}
        </div>
        <div class="skill-list">
            ${data.skills.map(skill => `<article class="skill-evidence">
                <h2>${escape(skill.name)}</h2>
                <div><blockquote>“${escape(skill.quote)}”</blockquote>
                    ${skill.experiences.length ? `<details class="record-edit"><summary>View source experience</summary>
                        ${skill.experiences.map(item => `<p><strong>${escape(item.context || item.category)}</strong> · ${escape(item.text)}</p>`).join("")}
                    </details>` : ""}
                </div>
            </article>`).join("") || '<p class="workspace-empty">Confirmed skills will appear here after skill review.</p>'}
        </div>`;
}

function savedView(data) {
    const sections = [
        ["Personalized recommendations", data.saved.filter(role => role.group)],
        ["Explored occupations", data.saved.filter(role => !role.group)],
    ];
    return `${heading("Directions to revisit", "Saved careers.", "Keep the careers you want to come back to in one place.")}
        ${sections.map(([name, roles]) => roles.length ? `<section class="saved-section">
            <h2 class="display">${name}</h2>
            <ul class="radar-careers">${roles.map((role, index) => careerRow(role, index, true)).join("")}</ul>
        </section>` : "").join("") || '<p class="workspace-empty">Mark a recommendation Interested or save a related occupation while exploring careers.</p>'}`;
}

function tasksView(data) {
    const open = data.tasks.filter(task => !task.done);
    const completed = data.tasks.filter(task => task.done);
    function rows(tasks) {
        return `<ul class="plan-list">${tasks.map(task => `<li>
            <div>${action(task.done ? "Reopen" : "Complete", "toggle-task", "task-check", "", `data-id="${escape(task.id)}" aria-label="${task.done ? "Reopen" : "Complete"} ${escape(task.text)}"`)}
                <p>${escape(task.text)}${task.career ? `<small>Next play · ${escape(task.career)}</small>` : ""}</p></div>
            ${action("Remove", "remove-task", "quiet-action remove", "", `data-id="${escape(task.id)}" aria-label="Remove ${escape(task.text)}"`)}
        </li>`).join("")}</ul>`;
    }
    return `${heading("Progress you can see", "Action plan.", "Set your own next steps or save ideas from a career detail page.")}
        <form class="workspace-form task-form" data-form="add-task">
            <label>New action<input name="text" maxlength="400" placeholder="e.g. Talk to someone working in the field" required></label>
            <button class="blue-action" type="submit">Add action${arrow("+")}</button>
        </form>
        <section class="plan-section"><h2 class="display">Up next <span>${open.length}</span></h2>
            ${open.length ? rows(open) : '<p class="workspace-empty">Your open actions will appear here.</p>'}</section>
        <section class="plan-section complete-section"><h2 class="display">Completed <span>${completed.length}</span></h2>
            ${completed.length ? rows(completed) : '<p class="workspace-empty">Completed actions will appear here.</p>'}</section>`;
}

export default function ({data, parentElement, setTriggerValue}) {
    const root = parentElement.querySelector(".workspace-overview");
    if (!root || !data) return;
    root.classList.toggle("workspace-part", Boolean(data.mode));
    if (data.mode) {
        root.innerHTML = {header: masthead, rail: playerRail, footer}[data.mode](data);
    } else {
        const content = {overview, experiences: experiencesView, skills: skillsView, saved: savedView, actions: tasksView};
        root.innerHTML = `${masthead(data)}<main class="frame workspace-layout">${playerRail(data)}
            <div class="workspace-main">${(content[data.view] || overview)(data)}</div></main>${footer(data)}`;
    }
    root.onclick = event => {
        const button = event.target.closest("button[data-action]");
        if (!button) return;
        const kind = button.dataset.action;
        if (!data.interactive && kind === "radar") {
            const expanded = button.getAttribute("aria-expanded") === "true";
            button.setAttribute("aria-expanded", String(!expanded));
            button.firstChild.textContent = expanded ? "View all careers" : "Show fewer careers";
            root.querySelectorAll("[data-extra]").forEach(row => { row.hidden = expanded; });
        } else if (data.interactive) {
            const id = button.dataset.id;
            setTriggerValue("action", {kind, id: id == null || kind.endsWith("task") ? id : Number(id)});
        } else {
            setTriggerValue("action", kind);
        }
    };
    root.onsubmit = event => {
        const form = event.target.closest("[data-form]");
        if (!form) return;
        event.preventDefault();
        const values = Object.fromEntries(new FormData(form));
        if (!values.text?.trim()) {
            const field = form.elements.text;
            field.setCustomValidity("Enter some details before saving.");
            field.reportValidity();
            field.oninput = () => field.setCustomValidity("");
            return;
        }
        setTriggerValue("action", {kind: form.dataset.form, id: Number(form.dataset.id), ...values});
    };
}

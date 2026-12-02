const views = new WeakMap();

const editorial = {
    "Strong Starting Points": ["Start with", "what you know.", "A direction close to your current preparation."],
    "Transferable Pathways": ["Put your experience", "to work.", "Build on what you’ve already done as you prepare for this work."],
    "Stretch Opportunities": ["Build toward", "what’s next.", "A direction to explore with additional experience or training."],
};

function escape(value) {
    return String(value ?? "").replace(/[&<>"']/g, character => ({
        "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    }[character]));
}

const mark = (text) => `<span aria-hidden="true" class="icon">${text}</span>`;
const button = (label, action, classes = "", icon = "", extra = "") =>
    `<button type="button" class="${classes}" data-action="${action}" ${extra}>${label}${icon && mark(icon)}</button>`;

function shell(data, content) {
    return `
        <header class="masthead">
            <div class="frame masthead-inner">
                <div class="brand" aria-label="NextPlay">nextplay${mark("↗")}</div>
                <div class="masthead-tools">
                    <p class="mono stage">05 / 05 <span>— Career discovery</span></p>
                    ${data.profiles ? `<label class="profile-picker">
                        <span class="mono">Preview</span>
                        <select data-focus="profile" data-picker="profile" aria-label="Preview profile">
                            ${Object.entries(data.profiles).map(([key, label]) =>
                                `<option value="${escape(key)}" ${key === data.profile ? "selected" : ""}>${escape(label)}</option>`).join("")}
                        </select>
                    </label>` : ""}
                </div>
            </div>
        </header>
        <main class="frame" id="career-main">${content}
            <footer class="footer">
                <span>Directions to explore. Readiness reflects typical preparation.</span>
                <span class="mono">${data.profiles ? "Illustrative preview · O*NET-informed" : "O*NET-informed career discovery"}</span>
            </footer>
            ${data.reportedEducation ? `<p class="quiet education-note">Occupational data describes typical
                preparation. Verify any specific program, certificate, or license separately.</p>` : ""}
        </main>`;
}

function allowedRoles(data, filter) {
    return data.roles.filter(role => filter === "all" ||
        (filter === "interested" ? role.interested : role.group === filter));
}

function interestButton(role) {
    const symbol = role.interested ? "★" : "☆";
    return button(mark(symbol) + (role.interested ? "Interested" : "I’m interested"),
        "interested", `control ${role.interested ? "saved" : ""}`, "",
        `aria-pressed="${role.interested}"`);
}

function overview(data, state, roles, role) {
    const filters = [["all", "All directions"], ...data.groups.map(group => [group, group]),
        ["interested", "Interested"]];
    return `
        <div class="overview-heading">
            <h1 tabindex="-1" data-focus="overview-heading">Explore your field.</h1>
            ${button("Review my evidence", "review", "text-button", "←")}
        </div>
        <nav class="filters" aria-label="Filter careers">
            ${filters.map(([key, label]) => {
                const count = data.roles.filter(item => item.group === key).length;
                return button(escape(label) + (count ? ` <span aria-label="${count} displayed">· ${count}</span>` : ""),
                    "filter", "filter", "",
                    `data-value="${escape(key)}" aria-pressed="${key === state.filter}"`);
            }).join("")}
        </nav>
        ${role ? `
            <div class="overview-grid">
                <div>
                    <nav class="career-list" aria-label="Career directions">
                        ${roles.map(item => button(
                            `<span class="list-number">${String(data.roles.indexOf(item) + 1).padStart(2, "0")}</span>
                            <span>${escape(item.title)}</span>`,
                            "select", "career-row", "→",
                            `data-value="${escape(item.code)}" aria-pressed="${item.code === role.code}"`
                        )).join("")}
                    </nav>
                    ${(state.filter === "all" && data.moreGroups.length || data.moreGroups.includes(state.filter))
                        ? button("Show more directions", "more", "text-button more", "+") : ""}
                </div>
                ${preview(role)}
            </div>
        ` : `
            <div class="empty">
                <h2>${state.filter === "interested" ? "Save a direction to come back to." : "No directions in this view."}</h2>
                ${state.filter === "all" ? (data.dismissed ? "<p>Restore dismissed careers to see them again.</p>" :
                    "<p>Career directions appear when a profile has a work interest or a confirmed skill.</p>") :
                    button("See all directions", "filter", "control", "→", 'data-value="all"')}
                ${!data.profiles && !data.roles.length && !data.dismissed
                    ? button("Choose interests", "choose-interests", "control", "→") : ""}
            </div>`}
        ${data.dismissed ? `<div class="restore">${button(
            `Restore dismissed careers (${data.dismissed})`, "restore", "text-button", "↺")}</div>` : ""}`;
}

function preview(role) {
    const [lineOne, lineTwo, note] = editorial[role.group] ?? ["Explore", "what’s next.", ""];
    return `
        <section class="preview" aria-label="Career preview">
            <div class="preview-meta">
                <span class="mono">O*NET / ${escape(role.code)}</span>
                <span class="readiness">${mark("↗")} ${escape(role.group)}</span>
            </div>
            <h2 class="display reveal">${escape(lineOne)}<br>${escape(lineTwo)}</h2>
            <div class="role-intro" aria-live="polite">
                <h3>${escape(role.title)}</h3>
                <p>${escape(role.summary)}</p>
            </div>
            <div class="actions">
                ${button("Explore this direction", "details", "control primary", "→")}
                ${interestButton(role)}
            </div>
            <p class="quiet readiness-note">${escape(note)}</p>
        </section>`;
}

function detail(roles, role) {
    return `
        <div class="detail-nav">
            ${button("Back to directions", "overview", "text-button back", "←")}
            ${button("Review my evidence", "review", "text-button", "←")}
        </div>
        <div class="detail-header">
            <div>
                <p class="mono detail-kicker">${escape(role.group)} / O*NET ${escape(role.code)}</p>
                <h1 class="display detail-title reveal" tabindex="-1" data-focus="detail-heading">${escape(role.title)}</h1>
            </div>
            <label class="role-picker">
                <span class="sr-only">Choose a career</span>
                <select data-picker="role" data-focus="role-picker">
                    ${roles.map(item => `<option value="${escape(item.code)}" ${item.code === role.code ? "selected" : ""}>${escape(item.title)}</option>`).join("")}
                </select>
            </label>
        </div>
        <section class="detail-row">
            <h2><span>01</span> Why you could fit</h2>
            <div class="detail-body">${fit(role)}</div>
        </section>
        <section class="detail-row">
            <h2><span>02</span> What to build</h2>
            <div class="detail-body preparation">
                ${role.priority ? `<p class="lead">${escape(role.priority)}</p>` : ""}
                ${role.education ? `<p>${escape(role.education)}</p>` : ""}
                ${role.gaps.length ? `<p><strong>Foundational skills to build.</strong> ${escape(role.gaps.join(", "))}.</p>` : ""}
                ${role.preparation.map(item => `<p>${escape(item)}</p>`).join("")}
                ${disclosure("Explore occupational details", "occupation", occupational(role))}
            </div>
        </section>
        <section class="detail-row next-play">
            <h2>03 / Your next play ${mark("↗")}</h2>
            <div class="detail-body">
                <p class="lead">${escape(role.nextStep)}</p>
                ${role.adjacent ? `<p>Consider an adjacent occupation with shorter typical preparation: <strong>${escape(role.adjacent)}</strong>.</p>` : ""}
            </div>
        </section>
        <div class="detail-actions">
            <div class="actions">
                ${interestButton(role)}
                ${button("Not for me", "dismiss", "control", "×")}
            </div>
            ${button("Explore another direction", "overview", "text-button", "→")}
        </div>
        <p class="quiet session-note">Interests and dismissals are saved for this session.</p>`;
}

function fit(role) {
    const evidence = role.evidence;
    const athletic = role.athleticLinks[0];
    const [work, activity] = role.work[0] ?? [];
    const [topic, words] = role.topics[0] ?? [];
    const lead = evidence ? evidence.text : athletic ? athletic[1] : work ? `${work} → ${activity}` :
        topic ? `${topic} → occupation tasks mention ${words.join(", ")}` :
        role.transfers[0]?.quote ?? "There’s limited profile evidence for this direction.";
    const supporting = [
        evidence?.interest ? `<p>Interest connection · ${escape(evidence.interest)}</p>` : "",
        ...role.work.map(([name, task]) => `<p>${escape(name)} → ${escape(task)}</p>`),
        ...role.topics.map(([name, terms]) => `<p>${escape(name)} → occupation tasks mention ${escape(terms.join(", "))}</p>`),
        ...role.athleticLinks.map(([action, explanation]) =>
            `<p>${escape(explanation)} <span class="quiet">Selected action · ${escape(action)}</span></p>`),
        ...role.transfers.map(({skill, quote, task, source, behavior}) => `<p><strong>${escape(skill)}</strong>
            ${behavior ? ` · ${escape(behavior)} · Selected action` : source ? ` · ${escape(source)}` : ""}
            · “${escape(quote)}”
            ${task ? `<span class="quiet"> · O*NET task: ${escape(task)}</span>` : ""}</p>`),
    ].join("");
    return `
        ${evidence ? `<p class="mono source-label">${escape(evidence.label)}</p>` : ""}
        <p class="lead">${escape(lead)}</p>
        ${evidence?.task ? `<p class="grounded-task"><strong>O*NET task.</strong> ${escape(evidence.task)}</p>` : ""}
        ${role.transfers.length ? `<ul class="chips" aria-label="Confirmed skills used in this role">
            ${role.transfers.map(({skill}) => `<li>${escape(skill)}</li>`).join("")}</ul>` : ""}
        <p class="quiet">These connections suggest work to explore. Occupational proficiency takes further evidence.</p>
        ${supporting ? disclosure("View supporting evidence", "evidence", supporting) : ""}`;
}

function disclosure(label, id, content) {
    return `<details class="disclosure">
        <summary data-focus="${id}"><span>${label}</span><span aria-hidden="true" class="disclosure-icon"></span></summary>
        <div class="disclosure-body">${content}</div>
    </details>`;
}

function occupational(role) {
    return `<p>${escape(role.description)}</p>
        <dl>
            <dt>Typical education</dt><dd>${escape(role.typicalEducation ?? "Unavailable")}</dd>
            <dt>Typical related experience</dt><dd>${escape(role.typicalExperience ?? "Unavailable")}</dd>
        </dl>
        <h3>Typical tasks</h3>
        ${role.tasks.length
            ? `<ul>${role.tasks.map(task => `<li>${escape(task)}</li>`).join("")}</ul>`
            : "<p>Typical tasks are unavailable for this role.</p>"}`;
}

function review(data) {
    const confirmed = Object.entries(data.confirmed);
    return `
        <div class="detail-nav">${button("Back to career discovery", "close-review", "text-button back", "←")}</div>
        <div class="review-heading">
            <p class="mono detail-kicker">Career discovery / Profile evidence</p>
            <h1 class="display" tabindex="-1" data-focus="review-heading">Review your evidence.</h1>
        </div>
        <section class="detail-row">
            <h2><span>01</span> Confirmed skills</h2>
            <div class="detail-body">
                ${confirmed.length ? confirmed.map(([skill, quote]) =>
                    `<p><strong>${escape(skill)}</strong> · “${escape(quote)}”</p>`).join("") :
                    "<p>This profile has no confirmed skills.</p>"}
            </div>
        </section>
        <section class="detail-row">
            <h2><span>02</span> Interests</h2>
            <div class="detail-body">${data.interests.length ?
                `<ul class="chips">${data.interests.map(interest => `<li>${escape(interest)}</li>`).join("")}</ul>` :
                "<p>This profile has no recorded interests.</p>"}</div>
        </section>`;
}

function focusKey(element) {
    return element?.dataset?.focus ||
        (element?.dataset?.action ? `${element.dataset.action}:${element.dataset.value ?? ""}` : "");
}

export default function ({ data, parentElement, setTriggerValue }) {
    const root = parentElement.querySelector(".career-discovery");
    if (!root || !data) return;
    const state = views.get(root) ?? {view: "overview", filter: "all"};
    if (state.profile !== data.profile) {
        Object.assign(state, {profile: data.profile, view: "overview", filter: "all", code: null});
    }
    views.set(root, state);
    let activeRole;

    function render({ focus = focusKey(parentElement.activeElement), top = false, keepDetails = true } = {}) {
        const openDetails = keepDetails ? [...root.querySelectorAll("details[open] summary")].map(focusKey) : [];
        const listScroll = root.querySelector(".career-list")?.scrollTop ?? 0;
        const roles = allowedRoles(data, state.filter);
        activeRole = roles.find(role => role.code === state.code) ?? roles[0];
        state.code = activeRole?.code;
        if (state.view === "details" && !activeRole) state.view = "overview";
        root.innerHTML = shell(data, state.view === "review" ? review(data) : state.view === "details"
            ? detail(roles, activeRole) : overview(data, state, roles, activeRole));
        const list = root.querySelector(".career-list");
        if (list) list.scrollTop = listScroll;
        for (const summary of root.querySelectorAll("details summary")) {
            if (openDetails.includes(focusKey(summary))) summary.parentElement.open = true;
        }
        const target = [...root.querySelectorAll("[data-focus], [data-action]")].find(el => focusKey(el) === focus);
        const fallback = focus ? root.querySelector("h1") : null;
        (target ?? fallback)?.focus({preventScroll: true});
        if (top) root.querySelector(".masthead").scrollIntoView({block: "start"});
    }

    root.onclick = (event) => {
        const target = event.target.closest("button[data-action]");
        if (!target) return;
        const {action, value} = target.dataset;
        switch (action) {
            case "select":
                state.code = value;
                render();
                break;
            case "filter":
                state.filter = value;
                render();
                break;
            case "details":
                state.view = "details";
                render({focus: "detail-heading", top: true});
                break;
            case "overview":
                state.view = "overview";
                render({focus: "overview-heading", top: true});
                break;
            case "review":
                if (!data.profiles) {
                    setTriggerValue("action", {kind: "review"});
                    break;
                }
                state.beforeReview = state.view;
                state.view = "review";
                render({focus: "review-heading", top: true});
                break;
            case "close-review":
                state.view = state.beforeReview ?? "overview";
                render({focus: "review:", top: true});
                break;
            case "dismiss":
                state.view = "overview";
                render({focus: "overview-heading", top: true});
                setTriggerValue("action", {kind: action, code: activeRole.code});
                break;
            case "interested":
            case "restore":
            case "more":
            case "choose-interests":
                if (state.pending) return;
                state.pending = true;
                setTriggerValue("action", {kind: action, code: activeRole?.code ?? null});
                break;
        }
    };
    root.onchange = (event) => {
        const {picker} = event.target.dataset;
        if (picker === "role") {
            state.code = event.target.value;
            render({keepDetails: false});
        }
        if (picker === "profile") setTriggerValue("action", {kind: "profile", profile: event.target.value});
    };
    state.pending = false;
    render();
}

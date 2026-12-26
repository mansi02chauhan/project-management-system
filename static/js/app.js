const API = '/api';

const $ = (id) => document.getElementById(id);
const sidebar = $('sidebar');
const toast = $('toast');
let user = null;
let toastTimer;

function saveTokens(data) {
    localStorage.setItem('access', data.access);
    // The refresh token changes on every refresh, so always keep the newest one.
    if (data.refresh) localStorage.setItem('refresh', data.refresh);
}

function clearTokens() {
    localStorage.removeItem('access');
    localStorage.removeItem('refresh');
    user = null;
    $('notify-list').replaceChildren();
    $('unread-count').hidden = true;
    setNotifications(false);
}

function showMessage(text, type) {
    clearTimeout(toastTimer);
    toast.textContent = text;
    toast.className = 'toast' + (type ? ' ' + type : '');
    toast.hidden = !text;
    if (text) toastTimer = setTimeout(() => { toast.hidden = true; }, 6000);
}

// A styled replacement for confirm(). Resolves to true only for Delete.
function confirmDelete(title, text) {
    const dialog = $('confirm-dialog');
    $('confirm-title').textContent = title;
    $('confirm-text').textContent = text;
    dialog.returnValue = '';
    dialog.showModal();
    return new Promise((resolve) => {
        dialog.addEventListener('close', () => resolve(dialog.returnValue === 'delete'), { once: true });
    });
}

function setMenu(open) {
    sidebar.classList.toggle('open', open);
    $('menu-button').setAttribute('aria-expanded', String(open));
}

function showAuth(name) {
    $('loader').hidden = true;
    $('app').hidden = true;
    $('auth').hidden = false;
    $('login-view').hidden = name !== 'login';
    $('register-view').hidden = name !== 'register';
}

function showPage(name) {
    $('loader').hidden = true;
    $('auth').hidden = true;
    $('app').hidden = false;
    $('overview-page').hidden = name !== 'overview';
    $('profile-page').hidden = name !== 'profile';
    $('teams-page').hidden = name !== 'teams';
    $('people-page').hidden = name !== 'people';
    $('projects-page').hidden = name !== 'projects';
    $('tasks-page').hidden = name !== 'tasks';
    $('page-title').textContent = { reports: 'Reports', tasks: 'Tasks', projects: 'Projects', overview: 'Overview', profile: 'My profile', teams: 'Teams', people: 'People & roles' }[name];
    if (name === 'people') loadPeople();
    $('reports-page').hidden = name !== 'reports';
    if (name === 'reports') loadReports();
    if (name === 'overview') loadDeadlines();
    setNotifications(false);
    loadNotifications();
    if (name === 'projects') loadProjects();
    if (name === 'tasks') loadTasks();
    if (name === 'teams') loadTeams();
    for (const link of document.querySelectorAll('nav a')) {
        if (link.dataset.page === name) link.setAttribute('aria-current', 'page');
        else link.removeAttribute('aria-current');
    }
    setMenu(false);
}

// Turns a DRF error response into readable lines.
function errorText(data) {
    if (!data) return 'Something went wrong. Please try again.';
    if (data.detail || data.error) return data.detail || data.error;
    if (data.non_field_errors) return data.non_field_errors.join(' ');
    return Object.entries(data)
        .map(([field, errors]) => `${field.replace('_', ' ')}: ${[].concat(errors).join(' ')}`)
        .join('\n');
}

async function request(path, body, token, method = body ? 'POST' : 'GET') {
    const headers = {};
    if (body) headers['Content-Type'] = 'application/json';
    if (token) headers['Authorization'] = `Bearer ${token}`;

    const response = await fetch(API + path, {
        method,
        headers,
        body: body ? JSON.stringify(body) : undefined,
    });
    const data = await response.json().catch(() => null);
    return { ok: response.ok, status: response.status, data };
}

async function renewTokens() {
    const refresh = localStorage.getItem('refresh');
    if (!refresh) return false;
    const result = await request('/accounts/refresh/', { refresh });
    if (result.ok) saveTokens(result.data);
    return result.ok;
}

// Each refresh token works only once, so requests made together share one renewal.
let renewal = null;

function refreshTokens() {
    renewal = renewal || renewTokens().finally(() => { renewal = null; });
    return renewal;
}

// Sends an authenticated request, refreshing an expired access token once.
// makeBody is a function so a retry picks up the new refresh token.
async function authRequest(path, makeBody, method) {
    const send = () => request(path, makeBody && makeBody(), localStorage.getItem('access'), method);
    let result = await send();
    if (result.status === 401 && await refreshTokens()) result = await send();
    return result;
}

function render() {
    const name = `${user.first_name} ${user.last_name}`.trim() || user.username;
    const checks = [
        ['First name', user.first_name],
        ['Last name', user.last_name],
        ['Email address', user.email],
        ['Phone number', user.phone],
    ];
    const percent = 100 * checks.filter(([, value]) => value).length / checks.length;
    const created = new Date(user.created_at);
    const fields = {
        name,
        initial: name.charAt(0).toUpperCase(),
        role: user.role,
        username: user.username,
        email: user.email || 'Not provided',
        phone: user.phone || 'Not provided',
        created: created.toLocaleString(undefined, { dateStyle: 'long', timeStyle: 'short' }),
        days: Math.max(0, Math.floor((Date.now() - created) / 86400000)),
        percent: `${percent}%`,
    };
    for (const element of document.querySelectorAll('[data-field]')) {
        element.textContent = fields[element.dataset.field];
    }

    $('people-link').hidden = user.role !== 'ADMIN';

    const hour = new Date().getHours();
    $('greeting').textContent = hour < 12 ? 'Good morning' : hour < 17 ? 'Good afternoon' : 'Good evening';
    $('completion').value = percent;
    $('checklist').replaceChildren(...checks.map(([label, value]) => {
        const item = document.createElement('li');
        item.textContent = value ? label : `${label} (missing)`;
        item.classList.toggle('done', Boolean(value));
        return item;
    }));
}

async function route() {
    if (!localStorage.getItem('access')) {
        showAuth(location.hash === '#register' ? 'register' : 'login');
        return;
    }
    try {
        if (!user) {
            const result = await authRequest('/accounts/profile/');
            if (result.status === 401) {
                clearTokens();
                showAuth('login');
                showMessage('Your session has ended. Please sign in again.');
                return;
            }
            if (!result.ok) throw new Error();
            user = result.data;
            render();
        }
        const page = location.hash.slice(1);
        const pages = ['profile', 'teams', 'projects', 'tasks', 'reports', ...(user.role === 'ADMIN' ? ['people'] : [])];
        showPage(pages.includes(page) ? page : 'overview');
    } catch {
        $('loader').hidden = true;
        showMessage('Could not load your account. Refresh the page to try again.');
    }
}

// Disables the submit button while the handler runs and reports network errors.
function onSubmit(formId, handler) {
    const form = document.getElementById(formId);
    form.addEventListener('submit', async (event) => {
        event.preventDefault();
        const button = form.querySelector('button');
        button.disabled = true;
        showMessage('');
        try {
            await handler(Object.fromEntries(new FormData(form)), form);
        } catch {
            showMessage('Could not reach the server.');
        } finally {
            button.disabled = false;
        }
    });
}

onSubmit('login-form', async (values, form) => {
    const result = await request('/accounts/login/', values);
    if (!result.ok) {
        showMessage(errorText(result.data));
        return;
    }
    saveTokens(result.data);
    form.reset();
    history.replaceState(null, '', '#overview');
    await route();
});

onSubmit('register-form', async (values, form) => {
    const result = await request('/accounts/register/', values);
    if (!result.ok) {
        showMessage(errorText(result.data));
        return;
    }
    form.reset();
    history.replaceState(null, '', '#login');
    showAuth('login');
    showMessage('Account created. You can now sign in.', 'success');
});

$('logout-button').addEventListener('click', async () => {
    try {
        await authRequest('/accounts/logout/', () => ({ refresh: localStorage.getItem('refresh') }));
    } catch {
        // Sign out on this device even if the server cannot be reached.
    }
    clearTokens();
    history.replaceState(null, '', '#login');
    showMessage('');
    showAuth('login');
});

$('menu-button').addEventListener('click', () => setMenu(!sidebar.classList.contains('open')));
document.addEventListener('keydown', (event) => { if (event.key === 'Escape') setMenu(false); });

for (const button of document.querySelectorAll('.reveal')) {
    button.addEventListener('click', () => {
        const input = button.previousElementSibling;
        const show = input.type === 'password';
        input.type = show ? 'text' : 'password';
        button.textContent = show ? 'Hide' : 'Show';
        button.setAttribute('aria-pressed', String(show));
    });
}

// A rough hint only; the server decides which passwords are accepted.
$('new-password').addEventListener('input', (event) => {
    const value = event.target.value;
    const score = [value.length >= 8, /[a-z]/.test(value) && /[A-Z]/.test(value),
        /\d/.test(value), /[^A-Za-z0-9]/.test(value)].filter(Boolean).length;
    $('strength').value = score;
    $('strength-text').textContent = value.length < 8
        ? 'Use at least 8 characters.'
        : `Strength: ${['', 'weak', 'fair', 'good', 'strong'][score]}`;
});

function setTheme(theme) {
    document.documentElement.dataset.theme = theme;
    for (const button of document.querySelectorAll('.theme-toggle')) {
        button.textContent = theme === 'dark' ? 'Light mode' : 'Dark mode';
    }
}
setTheme(localStorage.getItem('theme')
    || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'));
for (const button of document.querySelectorAll('.theme-toggle')) {
    button.addEventListener('click', () => {
        const theme = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
        localStorage.setItem('theme', theme);
        setTheme(theme);
    });
}

// Own profile and password
$('edit-profile').addEventListener('click', () => {
    const form = $('profile-form');
    form.reset();
    $('profile-error').textContent = '';
    for (const name of ['first_name', 'last_name', 'username', 'email', 'phone']) {
        form.elements[name].value = user[name] || '';
    }
    $('profile-dialog').showModal();
});

$('change-password').addEventListener('click', () => {
    const form = $('password-form');
    form.reset();
    $('password-error').textContent = '';
    // Hide any password left visible last time.
    for (const button of form.querySelectorAll('.reveal[aria-pressed="true"]')) button.click();
    $('password-dialog').showModal();
});

$('profile-cancel').addEventListener('click', () => $('profile-dialog').close());
$('password-cancel').addEventListener('click', () => $('password-dialog').close());

// Submits a form inside a dialog, showing any errors in the dialog itself.
function onDialogSubmit(name, send) {
    const form = $(`${name}-form`);
    form.addEventListener('submit', async (event) => {
        event.preventDefault();
        const button = form.querySelector('button[type="submit"]');
        button.disabled = true;
        $(`${name}-error`).textContent = '';
        try {
            const result = await send(Object.fromEntries(new FormData(form)));
            if (!result.ok) $(`${name}-error`).textContent = errorText(result.data);
        } catch {
            $(`${name}-error`).textContent = 'Could not reach the server.';
        } finally {
            button.disabled = false;
        }
    });
}

onDialogSubmit('profile', async (values) => {
    const result = await authRequest('/accounts/profile/', () => values, 'PATCH');
    if (result.ok) {
        user = result.data;
        render();
        $('profile-dialog').close();
        showMessage('Profile updated.', 'success');
    }
    return result;
});

onDialogSubmit('password', async (values) => {
    const result = await authRequest('/accounts/change-password/', () => values);
    if (result.ok) {
        $('password-dialog').close();
        clearTokens();
        history.replaceState(null, '', '#login');
        showAuth('login');
        showMessage('Password changed. Please sign in with your new password.', 'success');
    }
    return result;
});

// Teams
let teams = [];
let editingId = null;
let originalManager = '';

const canManage = () => ['ADMIN', 'MANAGER'].includes(user.role);

// Builds an element using textContent, so user data is never read as HTML.
function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
}

async function loadTeams() {
    $('new-team').hidden = !canManage();
    $('team-list').replaceChildren();
    $('team-status').textContent = 'Loading teams...';
    try {
        const result = await authRequest('/teams/');
        if (!result.ok) throw new Error();
        teams = result.data;
        renderTeams();
    } catch {
        $('team-status').textContent = 'Could not load teams. Refresh the page to try again.';
    }
}

// The same name always gets the same colour.
function colored(className, name) {
    const node = el('span', className, name.slice(0, 2).toUpperCase());
    const hue = [...name].reduce((total, letter) => total * 31 + letter.charCodeAt(0), 0) % 360;
    node.style.background = `hsl(${hue} 55% 42%)`;
    node.setAttribute('aria-hidden', 'true');
    return node;
}

// The manager has their own row, so leave them out of the member list.
const membersOf = (team) => team.member_names.filter((name) => name !== team.manager_name);
const plural = (count, word) => `${count} ${word}${count === 1 ? '' : 's'}`;

function teamCard(team) {
    const card = el('article', 'card team');
    const names = membersOf(team);

    const head = el('div', 'team-head');
    const title = el('div');
    title.append(el('h3', '', team.name), el('small', 'muted', plural(names.length, 'member')));
    head.append(colored('monogram', team.name), title);

    const manager = el('div', 'person');
    const label = el('div', '', team.manager_name || 'Not assigned');
    label.append(el('small', '', 'Team lead'));
    manager.append(colored('dot', team.manager_name || '?'), label);

    card.append(head, el('p', 'muted description', team.description || 'No description'), manager);

    if (names.length) {
        const details = el('details');
        const summary = el('summary');
        summary.append(...names.slice(0, 5).map((name) => colored('dot', name)));
        if (names.length > 5) summary.append(el('span', 'dot more', `+${names.length - 5}`));
        summary.append(el('span', 'view-all', 'View all'));
        const chips = el('div', 'chips');
        chips.append(...names.map((name) => el('span', 'badge', name)));
        details.append(summary, chips);
        card.append(details);
    } else {
        card.append(el('p', 'muted', 'No members yet'));
    }

    if (canManage()) {
        const edit = el('button', 'button ghost', 'Edit');
        const remove = el('button', 'button ghost danger', 'Delete');
        edit.addEventListener('click', () => openTeamForm(team));
        remove.addEventListener('click', () => deleteTeam(team));
        const actions = el('div', 'actions');
        actions.append(edit, remove);
        card.append(actions);
    }
    return card;
}

function renderTeams() {
    const term = $('team-search').value.trim().toLowerCase();
    const shown = teams.filter((team) => team.name.toLowerCase().includes(term));
    const sizes = teams.map((team) => membersOf(team).length);
    $('stat-teams').textContent = teams.length;
    $('stat-people').textContent = new Set(teams.flatMap(membersOf)).size;
    $('stat-average').textContent = teams.length
        ? (sizes.reduce((sum, size) => sum + size, 0) / teams.length).toFixed(1)
        : 0;
    $('team-status').textContent = shown.length
        ? `Showing ${shown.length} of ${plural(teams.length, 'team')}`
        : 'No teams to show.';
    $('team-list').replaceChildren(...shown.map(teamCard));
}

async function openTeamForm(team) {
    const isAdmin = user.role === 'ADMIN';
    let result;
    let managers;
    try {
        result = await authRequest('/accounts/users/');
        if (isAdmin) managers = await authRequest('/accounts/users/?role=manager');
    } catch {
        result = { ok: false };
    }
    if (!result.ok || (isAdmin && !managers.ok)) {
        showMessage('Could not load the list of users.');
        return;
    }
    const form = $('team-form');
    form.reset();
    editingId = team ? team.id : null;
    $('team-dialog-title').textContent = team ? 'Edit team' : 'New team';
    $('team-error').textContent = '';
    form.elements.name.value = team ? team.name : '';
    form.elements.description.value = team ? team.description : '';
    $('manager-field').hidden = !isAdmin;
    if (isAdmin) {
        const select = form.elements.manager;
        select.replaceChildren(
            new Option('Not assigned', ''),
            ...managers.data.map((option) => new Option(
                `${option.username} (${option.role === 'ADMIN' ? 'Admin' : 'Manager'})`, option.id)),
        );
        originalManager = String((team ? team.manager : user.id) || '');
        // Keep showing a current manager who is no longer in the list.
        if (originalManager && !managers.data.some((option) => String(option.id) === originalManager)) {
            select.add(new Option(team.manager_name, originalManager));
        }
        select.value = originalManager;
    }
    $('member-options').replaceChildren(...result.data.map((option) => {
        const label = el('label');
        const box = el('input');
        box.type = 'checkbox';
        box.value = option.id;
        box.checked = Boolean(team) && team.members.includes(option.id);
        label.append(box, option.username);
        return label;
    }));
    filterMembers();
    countSelected();
    $('team-dialog').showModal();
}

async function deleteTeam(team) {
    if (!await confirmDelete('Delete team?', `"${team.name}" and its projects and tasks will be removed. This cannot be undone.`)) return;
    try {
        const result = await authRequest(`/teams/${team.id}/`, null, 'DELETE');
        if (!result.ok) {
            showMessage(errorText(result.data));
            return;
        }
        showMessage('Team deleted.', 'success');
        await loadTeams();
    } catch {
        showMessage('Could not reach the server.');
    }
}

function filterMembers() {
    const term = $('member-search').value.trim().toLowerCase();
    for (const label of $('member-options').children) {
        label.hidden = !label.textContent.toLowerCase().includes(term);
    }
}

function countSelected() {
    const count = $('member-options').querySelectorAll('input:checked').length;
    $('selected-count').textContent = `(${count} selected)`;
}

$('member-search').addEventListener('input', filterMembers);
// Enter in the search box should not save the form.
$('member-search').addEventListener('keydown', (event) => { if (event.key === 'Enter') event.preventDefault(); });
$('member-options').addEventListener('change', countSelected);
$('team-search').addEventListener('input', renderTeams);
$('new-team').addEventListener('click', () => openTeamForm(null));
$('team-cancel').addEventListener('click', () => $('team-dialog').close());
$('team-form').addEventListener('submit', async (event) => {
    event.preventDefault();
    const form = event.target;
    const body = {
        name: form.elements.name.value,
        description: form.elements.description.value,
        members: [...form.querySelectorAll('input[type="checkbox"]:checked')].map((box) => Number(box.value)),
    };
    // The API sets the manager for managers. Admins choose one.
    if (user.role === 'ADMIN') {
        const chosen = form.elements.manager.value;
        if (!editingId || chosen !== originalManager) body.manager = chosen ? Number(chosen) : null;
    }
    const button = form.querySelector('button[type="submit"]');
    button.disabled = true;
    try {
        const result = editingId
            ? await authRequest(`/teams/${editingId}/`, () => body, 'PATCH')
            : await authRequest('/teams/', () => body);
        if (!result.ok) {
            $('team-error').textContent = errorText(result.data);
            return;
        }
        $('team-dialog').close();
        showMessage('Team saved.', 'success');
        await loadTeams();
    } catch {
        $('team-error').textContent = 'Could not reach the server.';
    } finally {
        button.disabled = false;
    }
});

// People and roles (admins only)
let people = [];

async function loadPeople() {
    $('people-list').replaceChildren();
    $('people-status').textContent = 'Loading people...';
    try {
        const result = await authRequest('/accounts/roles/');
        if (!result.ok) throw new Error();
        people = result.data;
        renderPeople();
    } catch {
        $('people-status').textContent = 'Could not load people. Refresh the page to try again.';
    }
}

function renderPeople() {
    const term = $('people-search').value.trim().toLowerCase();
    const shown = people.filter((person) => person.username.toLowerCase().includes(term));
    $('people-status').textContent = `Showing ${shown.length} of ${people.length} people`;
    $('people-list').replaceChildren(...shown.map((person) => {
        const row = el('div', 'person');
        const info = el('div', '', person.username);
        info.append(el('small', '', person.email || 'No email'));
        const select = el('select');
        select.setAttribute('aria-label', `Role for ${person.username}`);
        select.append(new Option('Admin', 'ADMIN'), new Option('Manager', 'MANAGER'), new Option('Employee', 'EMPLOYEE'));
        select.value = person.role;
        select.disabled = person.is_superuser || person.id === user.id;
        select.addEventListener('change', () => changeRole(person, select));
        const edit = el('button', 'button ghost', 'Edit');
        const remove = el('button', 'button ghost danger', 'Delete');
        edit.disabled = person.is_superuser && person.id !== user.id;
        remove.disabled = person.is_superuser || person.id === user.id;
        edit.addEventListener('click', () => openUserForm(person));
        remove.addEventListener('click', () => deleteUser(person));
        row.append(colored('dot', person.username), info, select, edit, remove);
        return row;
    }));
}

async function changeRole(person, select) {
    select.disabled = true;
    try {
        const result = await authRequest(`/accounts/roles/${person.id}/`, () => ({ role: select.value }), 'PATCH');
        if (result.ok) {
            person.role = result.data.role;
            showMessage(`${person.username} is now ${person.role.toLowerCase()}.`, 'success');
        } else {
            showMessage(errorText(result.data));
        }
    } catch {
        showMessage('Could not reach the server.');
    }
    select.value = person.role;
    select.disabled = false;
}

let editingUser = null;

function openUserForm(person) {
    const form = $('user-form');
    form.reset();
    editingUser = person;
    $('user-dialog-title').textContent = person ? 'Edit user' : 'New user';
    $('password-label').textContent = person ? 'New password (leave blank to keep)' : 'Password';
    $('user-error').textContent = '';
    for (const name of ['first_name', 'last_name', 'username', 'email', 'phone', 'role']) {
        if (person) form.elements[name].value = person[name] || '';
    }
    form.elements.password.required = !person;
    form.elements.role.disabled = Boolean(person) && (person.is_superuser || person.id === user.id);
    $('user-dialog').showModal();
}

async function deleteUser(person) {
    if (!await confirmDelete('Delete user?', `"${person.username}" will be removed from all teams, and their comments deleted. This cannot be undone.`)) return;
    try {
        const result = await authRequest(`/accounts/roles/${person.id}/`, null, 'DELETE');
        if (!result.ok) {
            showMessage(errorText(result.data));
            return;
        }
        showMessage('User deleted.', 'success');
        await loadPeople();
    } catch {
        showMessage('Could not reach the server.');
    }
}

$('new-user').addEventListener('click', () => openUserForm(null));
$('user-cancel').addEventListener('click', () => $('user-dialog').close());
$('user-form').addEventListener('submit', async (event) => {
    event.preventDefault();
    const form = event.target;
    // Disabled fields, such as your own role, are left out of FormData.
    const body = Object.fromEntries(new FormData(form));
    if (!body.password) delete body.password;
    const button = form.querySelector('button[type="submit"]');
    button.disabled = true;
    try {
        const result = editingUser
            ? await authRequest(`/accounts/roles/${editingUser.id}/`, () => body, 'PATCH')
            : await authRequest('/accounts/roles/', () => body);
        if (!result.ok) {
            $('user-error').textContent = errorText(result.data);
            return;
        }
        $('user-dialog').close();
        showMessage('User saved.', 'success');
        // Editing yourself changes the name shown around the app.
        if (editingUser && editingUser.id === user.id) {
            Object.assign(user, result.data);
            render();
        }
        await loadPeople();
    } catch {
        $('user-error').textContent = 'Could not reach the server.';
    } finally {
        button.disabled = false;
    }
});

$('people-search').addEventListener('input', renderPeople);

// Projects
const STATUSES = { PLANNING: 'Planning', IN_PROGRESS: 'In progress', ON_HOLD: 'On hold', COMPLETED: 'Completed' };
let projects = [];
let projectTeams = [];
let employees = [];
let editingProject = null;

async function loadProjects() {
    $('new-project').hidden = !canManage();
    $('project-list').replaceChildren();
    $('project-summary').replaceChildren();
    $('project-status').textContent = 'Loading projects...';
    try {
        const result = await authRequest('/projects/');
        if (!result.ok) throw new Error();
        projects = result.data;
        renderProjects();
    } catch {
        $('project-status').textContent = 'Could not load projects. Refresh the page to try again.';
    }
}

const day = (text) => new Date(`${text}T00:00`);
const showDay = (text) => day(text).toLocaleDateString(undefined, { dateStyle: 'medium' });

// How much of the planned time has passed, from 0 to 100.
function timeUsed(project) {
    const start = day(project.start_date);
    const length = day(project.end_date) - start;
    if (!length) return Date.now() >= start ? 100 : 0;
    return Math.round(Math.min(1, Math.max(0, (Date.now() - start) / length)) * 100);
}

function projectCard(project) {
    const card = el('article', 'card team');
    const head = el('div', 'team-head');
    const title = el('div');
    title.append(el('h3', '', project.name), el('small', 'muted', project.team_name));
    head.append(colored('monogram', project.name), title);

    const timeline = el('div');
    const bar = el('progress');
    bar.max = 100;
    bar.value = project.status === 'COMPLETED' ? 100 : timeUsed(project);
    bar.setAttribute('aria-label', 'Timeline');
    timeline.append(
        el('small', 'muted', `${showDay(project.start_date)} to ${showDay(project.end_date)}`),
        bar,
        el('small', 'muted', project.status === 'COMPLETED' ? 'Completed' : `${timeUsed(project)}% of the time used`),
    );

    const members = el('div', 'chips');
    members.append(...(project.member_names.length
        ? project.member_names.map((name) => el('span', 'badge', name))
        : [el('small', 'muted', 'No members yet')]));

    card.append(
        head,
        el('span', `status ${project.status}`, STATUSES[project.status]),
        el('p', 'muted description', project.description || 'No description'),
        timeline,
        members,
    );
    if (canManage()) {
        const edit = el('button', 'button ghost', 'Edit');
        const remove = el('button', 'button ghost danger', 'Delete');
        edit.addEventListener('click', () => openProjectForm(project));
        remove.addEventListener('click', () => deleteProject(project));
        const actions = el('div', 'actions');
        actions.append(edit, remove);
        card.append(actions);
    }
    return card;
}

function renderProjects() {
    const term = $('project-search').value.trim().toLowerCase();
    const status = $('project-filter').value;
    const shown = projects.filter((project) => (!status || project.status === status)
        && `${project.name} ${project.team_name}`.toLowerCase().includes(term));
    $('project-summary').replaceChildren(...Object.entries(STATUSES).map(([key, label]) => {
        const stat = el('div', 'card stat');
        stat.append(el('span', '', label), el('strong', '', projects.filter((project) => project.status === key).length));
        return stat;
    }));
    $('project-status').textContent = shown.length
        ? `Showing ${shown.length} of ${plural(projects.length, 'project')}`
        : 'No projects to show.';
    $('project-list').replaceChildren(...shown.map(projectCard));
}

// Only employees who belong to the chosen team can join its project.
function fillProjectMembers(selected) {
    const team = projectTeams.find((item) => String(item.id) === $('project-form').elements.team.value);
    const options = team ? employees.filter((person) => team.members.includes(person.id)) : [];
    $('project-members').replaceChildren(...options.map((person) => {
        const label = el('label');
        const box = el('input');
        box.type = 'checkbox';
        box.value = person.id;
        box.checked = selected.includes(person.id);
        label.append(box, person.username);
        return label;
    }));
    if (!options.length) {
        $('project-members').append(el('small', 'muted', team ? 'This team has no employees.' : 'Choose a team first.'));
    }
}

async function openProjectForm(project) {
    try {
        const [teamResult, userResult] = [await authRequest('/teams/'), await authRequest('/accounts/users/')];
        if (!teamResult.ok || !userResult.ok) throw new Error();
        projectTeams = teamResult.data;
        employees = userResult.data;
    } catch {
        showMessage('Could not load teams and members.');
        return;
    }
    const form = $('project-form');
    form.reset();
    editingProject = project;
    $('project-dialog-title').textContent = project ? 'Edit project' : 'New project';
    $('project-error').textContent = '';
    form.elements.team.replaceChildren(
        new Option('Choose a team', ''),
        ...projectTeams.map((team) => new Option(team.name, team.id)),
    );
    if (project) {
        for (const name of ['name', 'description', 'team', 'start_date', 'end_date', 'status']) {
            form.elements[name].value = project[name];
        }
    }
    fillProjectMembers(project ? project.members : []);
    $('project-dialog').showModal();
}

async function deleteProject(project) {
    if (!await confirmDelete('Delete project?', `"${project.name}" and its tasks will be removed. This cannot be undone.`)) return;
    try {
        const result = await authRequest(`/projects/${project.id}/`, null, 'DELETE');
        if (!result.ok) {
            showMessage(errorText(result.data));
            return;
        }
        showMessage('Project deleted.', 'success');
        await loadProjects();
    } catch {
        showMessage('Could not reach the server.');
    }
}

$('project-search').addEventListener('input', renderProjects);
$('project-filter').addEventListener('change', renderProjects);
$('new-project').addEventListener('click', () => openProjectForm(null));
$('project-cancel').addEventListener('click', () => $('project-dialog').close());
$('project-form').elements.team.addEventListener('change', () => fillProjectMembers([]));
$('project-form').addEventListener('submit', async (event) => {
    event.preventDefault();
    const form = event.target;
    const body = Object.fromEntries(new FormData(form));
    body.team = Number(body.team);
    body.members = [...$('project-members').querySelectorAll('input:checked')].map((box) => Number(box.value));
    const button = form.querySelector('button[type="submit"]');
    button.disabled = true;
    try {
        const result = editingProject
            ? await authRequest(`/projects/${editingProject.id}/`, () => body, 'PATCH')
            : await authRequest('/projects/', () => body);
        if (!result.ok) {
            $('project-error').textContent = result.data && result.data.non_field_errors
                ? result.data.non_field_errors.join(' ')
                : errorText(result.data);
            return;
        }
        $('project-dialog').close();
        showMessage('Project saved.', 'success');
        await loadProjects();
    } catch {
        $('project-error').textContent = 'Could not reach the server.';
    } finally {
        button.disabled = false;
    }
});

// Tasks
const TASK_STATUSES = { TODO: 'To do', IN_PROGRESS: 'In progress', REVIEW: 'Review', COMPLETED: 'Completed' };
let tasks = [];
let taskProjects = [];
let taskPeople = [];
let editingTask = null;

async function loadTasks() {
    $('new-task').hidden = !canManage();
    $('board').replaceChildren();
    $('task-status').textContent = 'Loading tasks...';
    try {
        const [taskResult, projectResult] = [await authRequest('/tasks/'), await authRequest('/projects/')];
        if (!taskResult.ok || !projectResult.ok) throw new Error();
        tasks = taskResult.data;
        taskProjects = projectResult.data;
        const chosen = $('task-project-filter').value;
        $('task-project-filter').replaceChildren(
            new Option('All projects', ''),
            ...taskProjects.map((project) => new Option(project.name, project.id)),
        );
        if (taskProjects.some((project) => String(project.id) === chosen)) $('task-project-filter').value = chosen;
        fillEmployeeFilter();
        renderBoard();
    } catch {
        $('task-status').textContent = 'Could not load tasks. Refresh the page to try again.';
    }
}

// Lists everyone who has at least one task.
function fillEmployeeFilter() {
    const assigned = new Map(tasks.flatMap((task) =>
        task.assigned_to.map((id, index) => [String(id), task.assigned_names[index]])));
    const chosen = $('task-employee-filter').value;
    $('task-employee-filter').replaceChildren(
        new Option('All employees', ''),
        ...[...assigned].sort((a, b) => a[1].localeCompare(b[1])).map(([id, name]) => new Option(name, id)),
    );
    if (assigned.has(chosen)) $('task-employee-filter').value = chosen;
}

async function showTask(id) {
    let result;
    try {
        result = await authRequest(`/tasks/${id}/`);
    } catch {
        result = { ok: false };
    }
    if (!result.ok) {
        showMessage('Could not load this task.');
        return;
    }
    const task = result.data;
    const when = (text) => new Date(text).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' });
    $('detail-title').textContent = task.title;
    $('detail-list').replaceChildren(...[
        ['Description', task.description || 'No description'],
        ['Project', task.project_name],
        ['Status', TASK_STATUSES[task.status]],
        ['Priority', task.priority.charAt(0) + task.priority.slice(1).toLowerCase()],
        ['Deadline', showDay(task.due_date)],
        ['Overdue', task.is_overdue ? `Yes, by ${plural(task.overdue_days, 'day')}` : 'No'],
        ['Assigned to', task.assigned_names.join(', ') || 'Unassigned'],
        ['Created by', task.created_by_name || 'Unknown'],
        ['Created', when(task.created_at)],
        ['Last updated', when(task.updated_at)],
    ].flatMap(([label, value]) => [el('dt', '', label), el('dd', '', value)]));
    commentTask = task.id;
    $('comment-form').reset();
    $('comment-error').textContent = '';
    $('comment-list').replaceChildren(el('small', 'muted', 'Loading comments...'));
    $('comment-count').textContent = '0';
    $('detail-dialog').showModal();
    await loadComments();
}

// Fixed icon drawings. Never pass user data to this.
function icon(path) {
    const holder = el('span', 'icon');
    holder.innerHTML = `<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${path}"/></svg>`;
    return holder;
}

const ICONS = {
    comment: 'M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z',
    edit: 'M12 20h9M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z',
    remove: 'M3 6h18M8 6V4h8v2M19 6l-1 14H6L5 6M10 11v5M14 11v5',
};

function iconButton(name, label, className) {
    const button = el('button', className);
    button.type = 'button';
    button.title = label;
    button.setAttribute('aria-label', label);
    button.append(icon(ICONS[name]));
    return button;
}

function taskCard(task) {
    const card = el('article', `task ${task.priority}`);

    const people = el('div', 'chips');
    people.append(...(task.assigned_names.length
        ? task.assigned_names.map((name) => el('span', 'badge', name))
        : [el('small', 'muted', 'Unassigned')]));

    const title = el('button', 'title-button', task.title);
    title.type = 'button';
    title.setAttribute('aria-label', `View details of ${task.title}`);
    title.addEventListener('click', () => showTask(task.id));

    card.append(
        title,
        el('small', 'muted', `${task.project_name} · ${task.priority.toLowerCase()} priority`),
    );
    if (task.description) card.append(el('p', 'muted description', task.description));
    card.append(
        el('small', task.is_overdue ? 'overdue' : 'muted', task.is_overdue
            ? `Overdue by ${plural(task.overdue_days, 'day')}: ${showDay(task.due_date)}`
            : `Due ${showDay(task.due_date)}`),
        people,
    );

    const talk = el('button', 'comment-button');
    talk.type = 'button';
    talk.setAttribute('aria-label', `Comments on ${task.title}`);
    talk.append(icon(ICONS.comment), 'Comments');
    talk.addEventListener('click', async () => {
        await showTask(task.id);
        $('comment-form').elements.content.focus();
    });
    const foot = el('div', 'task-foot');
    foot.append(talk);

    if (canManage()) {
        card.draggable = true;
        card.addEventListener('dragstart', (event) => event.dataTransfer.setData('text/plain', task.id));
        const move = el('select');
        move.setAttribute('aria-label', `Status of ${task.title}`);
        move.append(...Object.entries(TASK_STATUSES).map(([key, label]) => new Option(label, key)));
        move.value = task.status;
        move.addEventListener('change', () => moveTask(task, move.value));
        const edit = iconButton('edit', 'Edit task', 'task-action');
        const remove = iconButton('remove', 'Delete task', 'task-action danger');
        edit.addEventListener('click', () => openTaskForm(task));
        remove.addEventListener('click', () => deleteTask(task));
        const actions = el('div', 'actions');
        actions.append(edit, remove);
        card.append(move);
        foot.append(actions);
    }
    card.append(foot);
    return card;
}

function renderBoard() {
    const term = $('task-search').value.trim().toLowerCase();
    const project = $('task-project-filter').value;
    const priority = $('task-priority-filter').value;
    const status = $('task-status-filter').value;
    const employee = $('task-employee-filter').value;
    const shown = tasks.filter((task) => task.title.toLowerCase().includes(term)
        && (!project || String(task.project) === project)
        && (!priority || task.priority === priority)
        && (!status || task.status === status)
        && (!employee || task.assigned_to.includes(Number(employee))));
    $('task-status').textContent = `Showing ${shown.length} of ${plural(tasks.length, 'task')}`;
    $('board').replaceChildren(...Object.entries(TASK_STATUSES).map(([key, label]) => {
        const column = el('section', 'column');
        const inColumn = shown.filter((task) => task.status === key);
        const heading = el('h3', '', label);
        heading.append(el('span', 'badge', inColumn.length));
        column.append(heading, ...inColumn.map(taskCard));
        if (canManage()) {
            column.addEventListener('dragover', (event) => {
                event.preventDefault();
                column.classList.add('over');
            });
            column.addEventListener('dragleave', () => column.classList.remove('over'));
            column.addEventListener('drop', (event) => {
                event.preventDefault();
                column.classList.remove('over');
                const id = event.dataTransfer.getData('text/plain');
                const task = tasks.find((item) => String(item.id) === id);
                if (task) moveTask(task, key);
            });
        }
        return column;
    }));
}

async function moveTask(task, status) {
    if (task.status === status) return;
    try {
        const result = await authRequest(`/tasks/${task.id}/`, () => ({ status }), 'PATCH');
        if (result.ok) Object.assign(task, result.data);
        else showMessage(errorText(result.data));
    } catch {
        showMessage('Could not reach the server.');
    }
    renderBoard();
}

// Only employees who are members of the chosen project can be assigned.
function fillTaskMembers(selected) {
    const project = taskProjects.find((item) => String(item.id) === $('task-form').elements.project.value);
    const options = project ? taskPeople.filter((person) => project.members.includes(person.id)) : [];
    $('task-members').replaceChildren(...options.map((person) => {
        const label = el('label');
        const box = el('input');
        box.type = 'checkbox';
        box.value = person.id;
        box.checked = selected.includes(person.id);
        label.append(box, person.username);
        return label;
    }));
    if (!options.length) {
        $('task-members').append(el('small', 'muted', project
            ? 'This project has no members. Add them on the Projects page.'
            : 'Choose a project first.'));
    }
}

async function openTaskForm(task) {
    if (!taskProjects.length) {
        showMessage('Create a project first. Every task belongs to a project.');
        return;
    }
    try {
        const result = await authRequest('/accounts/users/');
        if (!result.ok) throw new Error();
        taskPeople = result.data;
    } catch {
        showMessage('Could not load the list of people.');
        return;
    }
    const form = $('task-form');
    form.reset();
    editingTask = task;
    $('task-dialog-title').textContent = task ? 'Edit task' : 'New task';
    $('task-error').textContent = '';
    form.elements.project.replaceChildren(
        new Option('Choose a project', ''),
        ...taskProjects.map((project) => new Option(project.name, project.id)),
    );
    if (task) {
        for (const name of ['title', 'description', 'project', 'status', 'priority', 'due_date']) {
            form.elements[name].value = task[name];
        }
    }
    fillTaskMembers(task ? task.assigned_to : []);
    $('task-dialog').showModal();
}

async function deleteTask(task) {
    if (!await confirmDelete('Delete task?', `"${task.title}" and its comments will be removed. This cannot be undone.`)) return;
    try {
        const result = await authRequest(`/tasks/${task.id}/`, null, 'DELETE');
        if (!result.ok) {
            showMessage(errorText(result.data));
            return;
        }
        showMessage('Task deleted.', 'success');
        await loadTasks();
    } catch {
        showMessage('Could not reach the server.');
    }
}

$('task-search').addEventListener('input', renderBoard);
$('task-project-filter').addEventListener('change', renderBoard);
$('task-priority-filter').addEventListener('change', renderBoard);
$('task-status-filter').addEventListener('change', renderBoard);
$('task-employee-filter').addEventListener('change', renderBoard);
$('detail-close').addEventListener('click', () => $('detail-dialog').close());
$('new-task').addEventListener('click', () => openTaskForm(null));
$('task-cancel').addEventListener('click', () => $('task-dialog').close());
$('task-form').elements.project.addEventListener('change', () => fillTaskMembers([]));
$('task-form').addEventListener('submit', async (event) => {
    event.preventDefault();
    const form = event.target;
    const body = Object.fromEntries(new FormData(form));
    body.project = Number(body.project);
    body.assigned_to = [...$('task-members').querySelectorAll('input:checked')].map((box) => Number(box.value));
    const button = form.querySelector('button[type="submit"]');
    button.disabled = true;
    try {
        const result = editingTask
            ? await authRequest(`/tasks/${editingTask.id}/`, () => body, 'PATCH')
            : await authRequest('/tasks/', () => body);
        if (!result.ok) {
            $('task-error').textContent = errorText(result.data);
            return;
        }
        $('task-dialog').close();
        showMessage('Task saved.', 'success');
        await loadTasks();
    } catch {
        $('task-error').textContent = 'Could not reach the server.';
    } finally {
        button.disabled = false;
    }
});

// Comments on the open task
let commentTask = null;

async function loadComments() {
    const taskId = commentTask;
    let result;
    try {
        result = await authRequest(`/comments/?task=${taskId}`);
    } catch {
        result = { ok: false };
    }
    // Another task may have been opened while this one was loading.
    if (taskId !== commentTask) return;
    if (!result.ok) {
        $('comment-list').replaceChildren(el('small', 'error', 'Could not load comments.'));
        return;
    }
    $('comment-count').textContent = result.data.length;
    $('comment-list').replaceChildren(...(result.data.length
        ? result.data.map(commentItem)
        : [emptyComments()]));
    // Keep the newest comment in view.
    $('comment-list').scrollTop = $('comment-list').scrollHeight;
}

function emptyComments() {
    const box = el('div', 'empty');
    box.append(el('strong', '', 'No comments yet'), 'Start the conversation below.');
    return box;
}

function commentItem(comment) {
    const item = el('article', 'comment');
    const body = el('div', 'comment-body');
    const edited = new Date(comment.updated_at) - new Date(comment.created_at) > 1000;
    const time = new Date(comment.created_at).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' });
    const text = el('p', '', comment.content);
    body.append(el('strong', '', comment.username), el('small', '', edited ? `${time} (edited)` : time), text);

    if (comment.user === user.id || user.role === 'ADMIN') {
        const edit = el('button', 'link-button', 'Edit');
        const remove = el('button', 'link-button danger', 'Delete');
        edit.type = remove.type = 'button';
        edit.addEventListener('click', () => editComment(comment, text, edit));
        remove.addEventListener('click', () => deleteComment(comment));
        body.append(edit, remove);
    }
    item.append(colored('dot', comment.username), body);
    return item;
}

// Swaps the text for a box. The same button then saves it.
async function editComment(comment, text, button) {
    const box = text.parentElement.querySelector('textarea');
    if (!box) {
        const input = el('textarea');
        input.rows = 3;
        input.value = comment.content;
        input.setAttribute('aria-label', 'Edit comment');
        text.hidden = true;
        text.after(input);
        button.textContent = 'Save';
        input.focus();
        return;
    }
    await sendComment(`/comments/${comment.id}/`, { content: box.value }, 'PATCH');
}

async function deleteComment(comment) {
    if (!await confirmDelete('Delete comment?', 'This comment will be removed. This cannot be undone.')) return;
    await sendComment(`/comments/${comment.id}/`, null, 'DELETE');
}

async function sendComment(path, body, method) {
    $('comment-error').textContent = '';
    try {
        const result = await authRequest(path, body && (() => body), method);
        if (!result.ok) {
            $('comment-error').textContent = result.data && result.data.content
                ? result.data.content.join(' ')
                : errorText(result.data);
            return false;
        }
        await loadComments();
        return true;
    } catch {
        $('comment-error').textContent = 'Could not reach the server.';
        return false;
    }
}

$('comment-form').elements.content.addEventListener('keydown', (event) => {
    if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) {
        event.preventDefault();
        const form = $('comment-form');
        // The button is disabled while a comment is being sent.
        if (!form.querySelector('button').disabled) form.requestSubmit();
    }
});

$('comment-form').addEventListener('submit', async (event) => {
    event.preventDefault();
    const form = event.target;
    const button = form.querySelector('button');
    button.disabled = true;
    const saved = await sendComment('/comments/', { task: commentTask, content: form.elements.content.value });
    if (saved) form.reset();
    button.disabled = false;
});

// Deadlines on the overview
function deadlineRow(task) {
    const row = el('button', 'deadline');
    row.type = 'button';
    const info = el('span');
    info.append(el('strong', '', task.title), el('small', '', `${task.project_name} · ${showDay(task.due_date)}`));

    const left = Math.round((day(task.due_date) - new Date().setHours(0, 0, 0, 0)) / 86400000);
    let text = left <= 0 ? 'Due today' : `In ${plural(left, 'day')}`;
    if (task.is_overdue) text = `${plural(task.overdue_days, 'day')} late`;

    row.append(info, el('span', task.is_overdue ? 'when late' : 'when', text));
    row.addEventListener('click', () => showTask(task.id));
    return row;
}

async function loadDeadlineList(name, path, emptyText) {
    let result;
    try {
        result = await authRequest(path);
    } catch {
        result = { ok: false };
    }
    if (!result.ok) {
        $(`${name}-count`).textContent = '–';
        $(`${name}-list`).replaceChildren(el('p', 'error', 'Could not load tasks.'));
        return;
    }
    // Earliest deadline first.
    const list = [...result.data].sort((a, b) => a.due_date.localeCompare(b.due_date));
    $(`${name}-count`).textContent = list.length;
    $(`${name}-list`).replaceChildren(...(list.length
        ? list.map(deadlineRow)
        : [el('p', 'empty', emptyText)]));
}

const loadUpcoming = () => loadDeadlineList(
    'upcoming', `/tasks/upcoming/?days=${$('upcoming-days').value}`, 'Nothing due in this period.');

function loadDeadlines() {
    loadDeadlineList('overdue', '/tasks/overdue/', 'Nothing is overdue.');
    loadUpcoming();
}

$('upcoming-days').addEventListener('change', loadUpcoming);

// Notifications
function setNotifications(open) {
    $('notify-panel').hidden = !open;
    $('bell').setAttribute('aria-expanded', String(open));
}

async function loadNotifications() {
    if (!user) return;
    const owner = user.id;
    let result;
    try {
        result = await authRequest('/notifications/');
    } catch {
        result = { ok: false };
    }
    // Someone else may have signed in while this was loading.
    if (!user || user.id !== owner) return;
    if (!result.ok) {
        $('notify-list').replaceChildren(el('p', 'error', 'Could not load notifications.'));
        return;
    }
    const unread = result.data.filter((item) => !item.is_read).length;
    $('unread-count').textContent = unread > 99 ? '99+' : unread;
    $('unread-count').hidden = !unread;
    $('bell').setAttribute('aria-label', `Notifications, ${unread} unread`);
    $('read-all').disabled = !unread;
    $('notify-list').replaceChildren(...(result.data.length
        ? result.data.map(noticeItem)
        : [el('p', 'empty', 'No notifications yet.')]));
}

function noticeItem(notice) {
    const item = el('button', notice.is_read ? 'notice' : 'notice new');
    item.type = 'button';
    const body = el('span', '', notice.message);
    body.append(el('small', '', new Date(notice.created_at).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })));
    item.append(body);
    item.addEventListener('click', async () => {
        setNotifications(false);
        if (!notice.is_read) await markRead(`/notifications/${notice.id}/mark_read/`);
        await showTask(notice.task);
    });
    return item;
}

async function markRead(path) {
    try {
        const result = await authRequest(path, null, 'POST');
        if (!result.ok) showMessage(errorText(result.data));
    } catch {
        showMessage('Could not reach the server.');
    }
    await loadNotifications();
}

$('bell').addEventListener('click', () => {
    const open = $('notify-panel').hidden;
    setNotifications(open);
    if (open) loadNotifications();
});
$('read-all').addEventListener('click', () => markRead('/notifications/mark_all_read/'));
document.addEventListener('click', (event) => {
    // composedPath still includes the panel when a clicked item has been redrawn.
    if (!event.composedPath().includes(document.querySelector('.notify'))) setNotifications(false);
});
document.addEventListener('keydown', (event) => { if (event.key === 'Escape') setNotifications(false); });
// Check for new notifications every 30 seconds while the tab is visible.
setInterval(() => { if (!document.hidden && !$('app').hidden) loadNotifications(); }, 30000);

// Reports
async function loadReports() {
    const owner = user.id;
    $('report-status').textContent = 'Loading reports...';
    $('report-body').hidden = true;
    $('report-refresh').disabled = true;
    try {
        const results = await Promise.all(['dashboard', 'projects', 'employees', 'overdue']
            .map((name) => authRequest(`/reports/${name}/`)));
        if (!results.every((result) => result.ok)) throw new Error();
        // Someone else may have signed in while this was loading.
        if (!user || user.id !== owner) return;
        renderReports(...results.map((result) => result.data));
        $('report-body').hidden = false;
        $('report-status').textContent = `Updated ${new Date().toLocaleTimeString(undefined, { timeStyle: 'short' })}`;
    } catch {
        $('report-status').textContent = 'Could not load reports. Press Refresh to try again.';
    } finally {
        $('report-refresh').disabled = false;
    }
}

function meter(percent, label) {
    const bar = el('progress');
    bar.max = 100;
    bar.value = percent;
    bar.setAttribute('aria-label', label);
    return bar;
}

// Columns are [heading, isNumber]. Cells are text or elements.
function reportTable(id, columns, rows, emptyText) {
    if (!rows.length) {
        $(id).replaceChildren(el('p', 'empty', emptyText));
        return;
    }
    const table = el('table');
    const headRow = el('tr');
    headRow.append(...columns.map(([title, isNumber]) => el('th', isNumber ? 'number' : '', title)));
    const head = el('thead');
    head.append(headRow);
    const body = el('tbody');
    body.append(...rows.map((cells) => {
        const row = el('tr');
        row.append(...cells.map((value, index) => {
            const cell = el('td', columns[index][1] ? 'number' : '');
            cell.append(value instanceof Node ? value : String(value));
            return cell;
        }));
        return row;
    }));
    table.append(head, body);
    $(id).replaceChildren(table);
}

function renderReports(totals, projectRows, employeeRows, overdueRows) {
    const tile = (label, value) => {
        const card = el('div', 'card stat');
        card.append(el('span', '', label), el('strong', '', value));
        return card;
    };
    const completion = tile('Completion', `${totals.completion_percentage}%`);
    completion.append(meter(totals.completion_percentage, 'Overall completion'));
    $('report-tiles').replaceChildren(
        tile('Projects', totals.total_projects),
        tile('Tasks', totals.total_tasks),
        tile('Overdue tasks', totals.overdue_tasks),
        completion,
    );

    const statuses = [
        ['To do', totals.todo_tasks],
        ['In progress', totals.in_progress_tasks],
        ['Review', totals.review_tasks],
        ['Completed', totals.completed_tasks],
    ];
    const largest = Math.max(1, ...statuses.map(([, count]) => count));
    $('status-chart').replaceChildren(...statuses.map(([label, count]) => {
        const row = el('div', 'bar-row');
        const track = el('div', 'bar-track');
        const bar = el('div', 'bar');
        bar.style.width = `${(count / largest) * 100}%`;
        track.append(bar);
        const share = totals.total_tasks ? Math.round((count / totals.total_tasks) * 100) : 0;
        row.title = `${label}: ${plural(count, 'task')} (${share}% of all tasks)`;
        row.append(el('span', '', label), track, el('strong', '', count));
        return row;
    }));

    reportTable('project-table',
        [['Project'], ['Tasks', true], ['To do', true], ['In progress', true], ['Review', true], ['Overdue', true], ['Completed']],
        projectRows.map((row) => {
            const done = el('div', 'done-cell');
            done.append(meter(row.completion_percentage, `${row.project_name} completion`), el('span', '', `${Math.round(row.completion_percentage)}%`));
            return [row.project_name, row.total_tasks, row.todo_tasks, row.in_progress_tasks, row.review_tasks,
                el('span', row.overdue_tasks ? 'bad' : '', row.overdue_tasks), done];
        }),
        'No projects to report.');

    // Busiest people first.
    reportTable('employee-table',
        [['Employee'], ['Total', true], ['To do', true], ['In progress', true], ['Completed', true]],
        [...employeeRows]
            .sort((a, b) => b.total_tasks - a.total_tasks || a.employee_name.localeCompare(b.employee_name))
            .map((row) => [row.employee_name, row.total_tasks, row.todo_tasks, row.in_progress_tasks, row.completed_tasks]),
        'No employees to report.');

    reportTable('overdue-table',
        [['Task'], ['Project'], ['Status'], ['Due date'], ['Days late', true]],
        overdueRows.map((row) => {
            const open = el('button', 'link-button', row.task_title);
            open.type = 'button';
            open.addEventListener('click', () => showTask(row.task_id));
            return [open, row.project_name, TASK_STATUSES[row.status], showDay(row.due_date),
                el('span', 'bad', row.overdue_days)];
        }),
        'Nothing is overdue.');
}

$('report-refresh').addEventListener('click', loadReports);

window.addEventListener('hashchange', route);
route();

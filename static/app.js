//Connect to backend server via Socket.IO
const socket = io();

//DOM Element Selectors -- landing flow (Step 1: choose Host or Join)
const landingSection = document.getElementById('landing-section');
const hostSection = document.getElementById('host-section');
const joinSection = document.getElementById('join-section');
const gameSection = document.getElementById('game-section');

const showHostBtn = document.getElementById('show-host-btn');
const showJoinBtn = document.getElementById('show-join-btn');
const backFromHostBtn = document.getElementById('back-from-host-btn');
const backFromJoinBtn = document.getElementById('back-from-join-btn');

const hostUsernameInput = document.getElementById('host-username-input');
const usernameInput = document.getElementById('username-input'); //Join form's username field
const codeInput = document.getElementById('code-input');

const roomDisplay = document.getElementById('room-display');
const chatBox = document.getElementById('chat-box');
const nestsContainer = document.getElementById('nests-container');
const msgInput = document.getElementById('msg-input');

//Track present players visually
let visualPlayers = {};
let isReady = false;

const USE_IMAGE_ASSETS = false;
const PLACEHOLDER_PALETTE = ['#d9a441', '#7fb6d9', '#6fae6f', '#c94f4f', '#b98cd6', '#e08e4f', '#5ec2b0', '#e0c65c'];

function colorForRole(roleName) {
    let hash = 0;
    for (let i = 0; i < roleName.length; i++) {
        hash = (hash * 31 + roleName.charCodeAt(i)) >>> 0;
    }
    return PLACEHOLDER_PALETTE[hash % PLACEHOLDER_PALETTE.length];
}

function initFixedNests() {
    nestsContainer.innerHTML = '';
    for (let i = 1; i <= 16; i++) {
        const node = document.createElement('div');
        node.className = 'player-node empty-nest';
        node.id = `nest-slot-${i}`;

        node.innerHTML = `
            <div class="nest-slot">
                <div class="egg-sprite"></div>
                <div class="bird-sprite"></div>
            </div>
            <div class="player-name-tag">#${i} (Empty)</div>
        `;

        nestsContainer.appendChild(node);
    }
}

initFixedNests();

//Helper function: Reject display names consisting only of numbers to prevent player number conflicts
function isPureNumeric(str) {
    return /^\d+$/.test(str);
}


showHostBtn.onclick = () => {
    landingSection.style.display = 'none';
    hostSection.style.display = 'block';
    hostUsernameInput.focus();
};

showJoinBtn.onclick = () => {
    landingSection.style.display = 'none';
    joinSection.style.display = 'block';
    usernameInput.focus();
};

backFromHostBtn.onclick = () => {
    hostSection.style.display = 'none';
    landingSection.style.display = 'block';
};

backFromJoinBtn.onclick = () => {
    joinSection.style.display = 'none';
    landingSection.style.display = 'block';
};

//Host Game Button
document.getElementById('host-btn').onclick = () => {
    const username = hostUsernameInput.value.trim();

    if (!username) {
        alert("Please enter a display name first!");
        return;
    }

    if (isPureNumeric(username)) {
        alert("Display name cannot be purely numbers! Please include letters to avoid player numbering confusion.");
        return;
    }

    socket.emit('create_room', { username: username });
};

//Join Game Button
document.getElementById('join-code-btn').onclick = () => {
    const username = usernameInput.value.trim();
    const code = codeInput.value.trim().toUpperCase();

    if (!username) {
        alert("Please enter a display name!");
        return;
    }

    if (isPureNumeric(username)) {
        alert("Display name cannot be purely numbers! Please include letters to avoid player numbering confusion.");
        return;
    }

    if (!code || code.length !== 8) {
        alert("Please enter a valid 8-character Room Code!");
        return;
    }

    socket.emit('join_room_code', { username: username, room_code: code });
};

//Also allow pressing 'Enter' inside
hostUsernameInput.addEventListener('keypress', (e) => {
    if (e.key === 'Enter') document.getElementById('host-btn').click();
});
codeInput.addEventListener('keypress', (e) => {
    if (e.key === 'Enter') document.getElementById('join-code-btn').click();
});

const readyBtn = document.getElementById('ready-btn');
if (readyBtn) {
    readyBtn.onclick = () => {
        isReady = !isReady;
        readyBtn.textContent = isReady ? "Unready" : "Ready";
        readyBtn.classList.toggle('ready-active', isReady);
        socket.emit('player_ready', { is_ready: isReady });
    };
}

function resetRoomUIState() {
    chatBox.innerHTML = '';
    visualPlayers = {};
    isReady = false;
    readyBtn.textContent = 'Ready';
    readyBtn.classList.remove('ready-active');
    replayBtn.style.display = 'none';
}

const exitBtn = document.getElementById('exit-btn');
exitBtn.onclick = () => {
    if (!confirm("Leave this room?")) return;
    socket.emit('leave_room');
};

const replayBtn = document.getElementById('replay-btn');
replayBtn.onclick = () => {
    socket.emit('play_again');
};

//Server confirms we've left -- snap back to the landing screen
socket.on('left_room', () => {
    gameSection.style.display = 'none';
    landingSection.style.display = 'block';
    resetRoomUIState();
});


socket.on('game_ended', (data) => {
    replayBtn.style.display = 'block';
});

//Broadcast when someone hits Play Again -- room stays open, board resets
socket.on('game_reset', () => {
    resetRoomUIState();
});

//Send Message / Command Button Click
document.getElementById('send-btn').onclick = sendMessage;

//Allow pressing 'Enter' key inside chat input box to submit
msgInput.addEventListener('keypress', (e) => {
    if (e.key === 'Enter') sendMessage();
});

function sendMessage() {
    const msg = msgInput.value.trim();
    if (!msg) return;

    if (msg.startsWith('/start')) {
        socket.emit('start_game');
    } else if (msg.startsWith('/reveal')) {
        socket.emit('reveal_mayor');
    } else if (msg.startsWith('/vote ')) {
        const target = msg.substring(6).trim();
        socket.emit('submit_day_vote', { target: target });
    } else if (msg.startsWith('/target ')) {
        const target = msg.substring(8).trim();
        socket.emit('submit_night_action', { target: target });
    } else {
        socket.emit('send_chat', { message: msg });
    }

    msgInput.value = '';
}

// --- FIXED NESTS & DYNAMIC EGGS HELPERS ---

//Spawns a dynamic egg into its assigned fixed nest slot (#1 through #16)
function placeDynamicEggInNest(username, playerNumber) {
    if (visualPlayers[username]) return;

    const slotNode = document.getElementById(`nest-slot-${playerNumber}`);
    if (slotNode) {
        slotNode.classList.remove('empty-nest');
        slotNode.id = `nest-${username}`;

        //Show the egg sprite dynamically
        const eggSprite = slotNode.querySelector('.egg-sprite');
        if (eggSprite) {
            eggSprite.style.display = 'block';
        }

        //Update the name tag
        const nameTag = slotNode.querySelector('.player-name-tag');
        if (nameTag) {
            nameTag.textContent = `#${playerNumber} ${username}`;
        }

        visualPlayers[username] = { alive: true, number: playerNumber };
    }
}

function renderRosterFromServer(players) {
    initFixedNests();
    visualPlayers = {};
    players.forEach(p => placeDynamicEggInNest(p.username, p.number));
}

function revealBirdInNest(username, roleName) {
    const node = document.getElementById(`nest-${username}`);
    if (!node) return;

    node.classList.add('eliminated');

    const eggSprite = node.querySelector('.egg-sprite');
    const birdSprite = node.querySelector('.bird-sprite');
    if (eggSprite) eggSprite.style.display = 'none';

    if (birdSprite) {
        birdSprite.style.display = 'block';
        if (USE_IMAGE_ASSETS) {
            const formattedRole = roleName.toLowerCase().replace(/\s+/g, '_');
            birdSprite.style.backgroundImage = `url('/static/assets/bird_${formattedRole}.png')`;
        } else {
            //Placeholder
            birdSprite.style.backgroundImage = 'none';
            birdSprite.style.backgroundColor = colorForRole(roleName);
            birdSprite.style.borderRadius = '50%';
            birdSprite.style.display = 'flex';
            birdSprite.style.alignItems = 'center';
            birdSprite.style.justifyContent = 'center';
            birdSprite.style.fontSize = '9px';
            birdSprite.style.fontWeight = 'bold';
            birdSprite.style.color = '#1c130d';
            birdSprite.style.textAlign = 'center';
            birdSprite.style.lineHeight = '1.1';
            birdSprite.textContent = roleName;
        }
    }
}

//Room Creation Success
socket.on('room_created', (data) => {
    landingSection.style.display = 'none';
    hostSection.style.display = 'none';
    joinSection.style.display = 'none';
    gameSection.style.display = 'block';
    roomDisplay.textContent = `BLACK BIRDS ROOM CODE: ${data.room_code}`;
    //Nest grid is populated by the 'roster_update' broadcast the server
    //sends right after this, not here -- see renderRosterFromServer().
});

//Room Join Success
socket.on('room_joined_success', (data) => {
    landingSection.style.display = 'none';
    hostSection.style.display = 'none';
    joinSection.style.display = 'none';
    gameSection.style.display = 'block';
    roomDisplay.textContent = `BLACK BIRDS ROOM CODE: ${data.room_code}`;
});

socket.on('roster_update', (data) => {
    renderRosterFromServer(data.players || []);
});

//System Broadcast Messages
socket.on('system_message', (data) => {
    appendMessage(`[BLACK BIRDS]: ${data}`, 'msg-system');
});

socket.on('player_eliminated', (data) => {
    revealBirdInNest(data.username, data.role);
});

//Player Chat Broadcasts
socket.on('receive_chat', (data) => {
    appendMessage(`${data.sender}: ${data.message}`, 'msg-line');
});

//Private Secret Role Assignment Payload
socket.on('role_assignment', (data) => {
    appendMessage(`===========================================`, 'msg-role');
    appendMessage(`[IDENTITY] Role: ${data.role} | Team: ${data.team}`, 'msg-role');
    appendMessage(`===========================================`, 'msg-role');
});

socket.on('teammate_roster', (data) => {
    appendMessage(`--- YOUR BLACK BIRDS TEAM ---`, 'msg-role');
    (data.teammates || []).forEach(mate => {
        appendMessage(`${mate.username}: ${mate.role}`, 'msg-role');
    });
    appendMessage(`-----------------------------`, 'msg-role');
});

socket.on('investigation_result', (data) => {
    appendMessage(`[INVESTIGATION] ${data.result}`, 'msg-role');
});

//Game Over Alert
socket.on('game_over_notification', (data) => {
    appendMessage(`[NOTICE]: ${data}`, 'msg-system');
});

//Helper function to append messages cleanly to chat window
function appendMessage(text, className = 'msg-line') {
    const p = document.createElement('p');
    p.textContent = text;
    p.className = className;
    chatBox.appendChild(p);

    //Auto-scroll chat box down to newest message
    chatBox.scrollTop = chatBox.scrollHeight;
}
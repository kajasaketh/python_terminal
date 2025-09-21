const screen = document.getElementById('screen');
const form = document.getElementById('cmdform');
const cmdInput = document.getElementById('cmd');

form.addEventListener('submit', async (e) => {
    e.preventDefault();
    const cmd = cmdInput.value.trim();
    if (!cmd) return;

    screen.innerText += `\n$ ${cmd}\n`;
    cmdInput.value = '';

    try {
        const res = await fetch('/terminal', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ cmd })
        });
        const data = await res.json();
        screen.innerText += data.output + '\n';
        screen.scrollTop = screen.scrollHeight;
    } catch (err) {
        screen.innerText += `Error: ${err}\n`;
    }
});

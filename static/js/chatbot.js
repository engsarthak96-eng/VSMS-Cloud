(function () {
  const form = document.getElementById('chatForm');
  const input = document.getElementById('chatInput');
  const messages = document.getElementById('chatMessages');
  if (!form || !input || !messages) return;

  function addMessage(text, type) {
    const item = document.createElement('div');
    item.className = 'chat-msg ' + type;
    const label = type === 'bot' ? 'VSMS AI' : 'You';
    item.innerHTML = '<strong>' + label + '</strong><br>' + text.replace(/\n/g, '<br>');
    messages.appendChild(item);
    messages.scrollTop = messages.scrollHeight;
  }

  async function ask(question) {
    addMessage(question, 'user');
    input.value = '';
    try {
      const response = await fetch('/api/chatbot', {
        method: 'POST',
        headers: {'Content-Type': 'application/json', 'X-CSRF-Token': document.querySelector('meta[name=csrf-token]')?.content || ''},
        body: JSON.stringify({message: question})
      });
      const data = await response.json();
      addMessage(data.reply || 'Sorry, I could not process that request.', 'bot');
    } catch (error) {
      addMessage('The AI assistant is temporarily unavailable. Please try again.', 'bot');
    }
  }

  form.addEventListener('submit', function (event) {
    event.preventDefault();
    const question = input.value.trim();
    if (question) ask(question);
  });

  document.querySelectorAll('.chat-suggestions button').forEach(function (button) {
    button.addEventListener('click', function () { ask(button.dataset.q); });
  });
})();

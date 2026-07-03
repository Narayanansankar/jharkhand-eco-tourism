document.addEventListener('DOMContentLoaded', function() {
    // This function runs when the page is fully loaded.
    // It checks which page is currently active and initializes the necessary JavaScript for it.
    
    if (document.querySelector('.hero')) initializeMainPage();
    if (document.getElementById('login-form')) initializeLoginPage();
    if (document.getElementById('register-form')) initializeRegisterPage();
});

// --- INITIALIZATION FUNCTIONS ---

function initializeMainPage() {
    window.addEventListener('scroll', () => {
        const header = document.querySelector('header');
        header.classList.toggle('scrolled', window.scrollY > 50);
    });

    document.querySelector('.explore-btn').addEventListener('click', () => {
        window.scrollTo({
            top: document.querySelector('.features').offsetTop - 80,
            behavior: 'smooth'
        });
    });

    initializeChatbot();
}

function initializeLoginPage() {
    const form = document.getElementById('login-form');
    form.addEventListener('submit', async (e) => {
        e.preventDefault();
        const email = document.getElementById('email').value;
        const password = document.getElementById('password').value;
        const errorDiv = document.getElementById('form-error');

        const response = await fetch('/login', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ email, password })
        });
        const data = await response.json();
        
        if (data.success) {
            window.location.href = data.redirect_url;
        } else {
            errorDiv.textContent = data.message;
            errorDiv.style.display = 'block';
        }
    });
}

function initializeRegisterPage() {
    const form = document.getElementById('register-form');
    const roleRadios = document.querySelectorAll('input[name="role"]');
    const guideFields = document.getElementById('guide-fields');
    const errorDiv = document.getElementById('form-error');

    roleRadios.forEach(radio => {
        radio.addEventListener('change', (event) => {
            guideFields.style.display = (event.target.value === 'guide') ? 'block' : 'none';
        });
    });
    
    form.addEventListener('submit', async (e) => {
        e.preventDefault();
        const payload = {
            role: document.querySelector('input[name="role"]:checked').value,
            username: document.getElementById('username').value,
            email: document.getElementById('email').value,
            password: document.getElementById('password').value
        };
        if (payload.role === 'guide') {
            payload.bio = document.getElementById('bio').value;
            payload.location = document.getElementById('location').value;
            payload.languages = document.getElementById('languages').value;
            payload.expertise = document.getElementById('expertise').value;
        }
        
        const response = await fetch('/register', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        const data = await response.json();
        
        if (data.success) {
            window.location.href = data.redirect_url;
        } else {
            errorDiv.textContent = data.message;
            errorDiv.style.display = 'block';
        }
    });
}

// --- CHATBOT FUNCTIONALITY ---

function initializeChatbot() {
    const chatbotToggle = document.getElementById('chatbotToggle');
    const chatbotWindow = document.getElementById('chatbotWindow');
    const chatbotClose = document.getElementById('chatbotClose');
    const newChatBtn = document.getElementById('newChatBtn');
    const chatbotMessages = document.getElementById('chatbotMessages');
    const userInput = document.getElementById('userInput');
    const sendMessage = document.getElementById('sendMessage');
    const typingIndicator = document.getElementById('typingIndicator');
    
    const welcomeMessage = "Johar! I'm your **Jharkhandi Dost**, ready to help you explore our beautiful land! What adventure can we plan today?";

    function applySyntaxHighlighting(htmlString) {
        const highlights = {
            'Johar': 'highlight-green', 'Namaste': 'highlight-green', 'Sarhul': 'highlight-green',
            'Sohrai': 'highlight-green', 'tribal': 'highlight-green', 'Handia': 'highlight-green',
            'Rugra': 'highlight-green', 'waterfall': 'highlight-blue', 'waterfalls': 'highlight-blue',
            'Ranchi': 'highlight-blue', 'Jamshedpur': 'highlight-blue', 'Netarhat': 'highlight-blue',
            'Betla National Park': 'highlight-blue', 'Dalma Wildlife Sanctuary': 'highlight-blue',
            'Parasnath Hills': 'highlight-blue', 'Booking': 'highlight-orange', 'Safety': 'highlight-orange',
            'Permit': 'highlight-orange', 'Verified': 'highlight-orange'
        };
        let highlightedHtml = htmlString;
        for (const [keyword, cssClass] of Object.entries(highlights)) {
            const regex = new RegExp(`\\b(${keyword})\\b`, 'gi');
            highlightedHtml = highlightedHtml.replace(regex, `<span class="${cssClass}">$1</span>`);
        }
        return highlightedHtml;
    }

    chatbotToggle.addEventListener('click', () => {
        const isVisible = chatbotWindow.style.display === 'flex';
        chatbotWindow.style.display = isVisible ? 'none' : 'flex';
        if (!isVisible) {
            loadChatHistory();
            userInput.focus();
        }
    });

    chatbotClose.addEventListener('click', () => { chatbotWindow.style.display = 'none'; });

    newChatBtn.addEventListener('click', async () => {
        try {
            const response = await fetch('/api/chat_history/clear', { method: 'POST' });
            if (response.ok) {
                loadChatHistory();
            } else { console.error("Failed to clear chat history."); }
        } catch (error) { console.error("Error clearing chat history:", error); }
    });
    
    function showTypingIndicator() {
        typingIndicator.style.display = 'block';
        chatbotMessages.scrollTop = chatbotMessages.scrollHeight;
    }

    function hideTypingIndicator() {
        typingIndicator.style.display = 'none';
    }

    async function loadChatHistory() {
        chatbotMessages.innerHTML = '';
        try {
            const response = await fetch('/api/chat_history');
            if (response.status === 401) {
                 addMessage('Please <a href="/login">log in</a> to start chatting and save your history.', false);
                 return;
            }
            if (!response.ok) return;
            const history = await response.json();
            if (history.length === 0) {
                 addMessage(welcomeMessage, false);
            } else {
                history.forEach(msg => addMessage(msg.message, msg.is_user_message));
            }
        } catch (error) { console.error("Could not load chat history", error); }
    }

    function addMessage(message, isUser) {
        const messageDiv = document.createElement('div');
        messageDiv.classList.add('message', isUser ? 'user-message' : 'bot-message');
        if (!isUser) {
            const formattedHtml = marked.parse(message);
            messageDiv.innerHTML = applySyntaxHighlighting(formattedHtml);
        } else {
            messageDiv.textContent = message;
        }
        chatbotMessages.appendChild(messageDiv);
        chatbotMessages.scrollTop = chatbotMessages.scrollHeight;
    }

    async function handleUserMessage() {
        const message = userInput.value.trim();
        if (!message) return;
        
        addMessage(message, true);
        userInput.value = '';
        showTypingIndicator();

        const botMessageDiv = document.createElement('div');
        botMessageDiv.classList.add('message', 'bot-message');
        chatbotMessages.appendChild(botMessageDiv);

        try {
            const response = await fetch('/api/chat', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ message: message })
            });

            if (response.status === 401) {
                hideTypingIndicator();
                botMessageDiv.innerHTML = 'Your session has expired. Please <a href="/login">log in</a> again to continue.';
                return;
            }

            hideTypingIndicator();
            const reader = response.body.getReader();
            const decoder = new TextDecoder();
            let fullResponseMarkdown = '';

            while (true) {
                const { done, value } = await reader.read();
                if (done) break;
                const chunk = decoder.decode(value, { stream: true });
                fullResponseMarkdown += chunk;
                const formattedHtml = marked.parse(fullResponseMarkdown);
                botMessageDiv.innerHTML = applySyntaxHighlighting(formattedHtml);
                chatbotMessages.scrollTop = chatbotMessages.scrollHeight;
            }
        } catch (error) {
            hideTypingIndicator();
            console.error('Error connecting to backend:', error);
            botMessageDiv.textContent = "I'm having trouble connecting. Please ensure the backend is running.";
        }
    }

    sendMessage.addEventListener('click', handleUserMessage);
    userInput.addEventListener('keypress', (e) => {
        if (e.key === 'Enter') handleUserMessage();
    });
}
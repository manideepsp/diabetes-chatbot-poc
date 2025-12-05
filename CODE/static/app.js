// API Configuration (relative to current host). Use window namespace to avoid redeclare.
window.API_BASE_URL = window.API_BASE_URL || '/api';
const API_BASE_URL = window.API_BASE_URL;

// Global state
let currentSessionId = null;
let currentQuestion = null;
let isProcessing = false;
let totalQuestions = 46; // Total number of questions in the assessment

// Initialize on page load
document.addEventListener('DOMContentLoaded', function() {
    initializeApp();
    setupEventListeners();
});

// Setup event listeners
function setupEventListeners() {
    const userInput = document.getElementById('user-input');
    const sendBtn = document.getElementById('send-btn');
    
    // Enter key to send
    userInput.addEventListener('keypress', function(e) {
        if (e.key === 'Enter' && !isProcessing) {
            sendMessage();
        }
    });
    
    // Disable send button when input is empty
    userInput.addEventListener('input', function() {
        sendBtn.disabled = !this.value.trim();
    });
}

// Initialize the application
async function initializeApp() {
    try {
        showLoading(true);
        const userId = localStorage.getItem('user_id');
        if (!userId) {
            window.location.href = '/login.html';
            return;
        }
        // Create session will render the first question if available.
        await createSession();
    } catch (error) {
        console.error('Initialization error:', error);
        showError('Failed to initialize. Please refresh the page.');
    } finally {
        showLoading(false);
    }
}

// Create a new session
async function createSession() {
    try {
        const response = await fetch(`${API_BASE_URL}/sessions`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ user_id: localStorage.getItem('user_id') })
        });
        
        if (!response.ok) {
            throw new Error('Failed to create session');
        }
        
        const data = await response.json();
        currentSessionId = data.session_id;
        // Request first question via message API to standardize flow
        await requestFirstQuestion();
        
        return data;
    } catch (error) {
        console.error('Error creating session:', error);
        throw error;
    }
}

// Request first question without adding a user bubble
async function requestFirstQuestion() {
    if (!currentSessionId) return;
    try {
        showLoading(true);
        const response = await fetch(`${API_BASE_URL}/sessions/${currentSessionId}/message`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ message: 'start' })
        });
        if (!response.ok) {
            throw new Error('Failed to get first question');
        }
        const data = await response.json();
        if (data.next_question && data.next_question.question) {
            displayQuestion(data.next_question);
            updateProgressFromState(data);
        }
    } catch (error) {
        console.error('Error requesting first question:', error);
        showError('Failed to load the first question. Please refresh.');
    } finally {
        showLoading(false);
    }
}

// Get current question
async function getCurrentQuestion() {
    if (!currentSessionId) return;
    
    try {
        const response = await fetch(`${API_BASE_URL}/sessions/${currentSessionId}/question`);
        
        if (!response.ok) {
            throw new Error('Failed to get question');
        }
        
        const data = await response.json();
        
        if (data.current_question && data.current_question.question) {
            // Sync totalQuestions from backend to prevent mismatch
            if (data.progress && typeof data.progress.total_questions === 'number') {
                totalQuestions = data.progress.total_questions;
            }
            displayQuestion(data.current_question);
            updateProgress(data.progress);
        } else if (data.current_question && data.current_question.type === 'complete') {
            // All questions completed, get assessment
            await getRiskAssessment();
        }
        
        return data;
    } catch (error) {
        console.error('Error getting question:', error);
        throw error;
    }
}

// Display question
function displayQuestion(questionData) {
    currentQuestion = questionData;
    const questionContainer = document.getElementById('question-container');
    const questionText = document.getElementById('question-text');
    const questionOptions = document.getElementById('question-options');
    const inputContainer = document.getElementById('input-container');
    const assessmentContainer = document.getElementById('assessment-container');
    
    // Hide assessment if showing
    assessmentContainer.style.display = 'none';
    
    // Show question container
    questionContainer.style.display = 'block';
    inputContainer.style.display = 'block';
    
    // Set question text
    questionText.textContent = questionData.question;
    // Also add as a chat bubble for bot
    addMessageToChat('bot', questionData.question);
    
    // Clear previous options
    questionOptions.innerHTML = '';
    
    // Display options if available
    if (questionData.options && questionData.options.length > 0) {
        const optionsContainer = document.createElement('div');
        optionsContainer.className = 'd-flex flex-wrap gap-2';
        
        questionData.options.forEach(option => {
            const optionBtn = document.createElement('button');
            optionBtn.className = 'option-button btn';
            optionBtn.textContent = option;
            optionBtn.onclick = function() {
                // Remove selected class from all buttons
                optionsContainer.querySelectorAll('.option-button').forEach(btn => {
                    btn.classList.remove('selected');
                });
                // Add selected class to clicked button
                this.classList.add('selected');
                // Set input value
                document.getElementById('user-input').value = option;
                // Enable send button
                document.getElementById('send-btn').disabled = false;
            };
            optionsContainer.appendChild(optionBtn);
        });
        
        questionOptions.appendChild(optionsContainer);
    }
    
    // Focus on input
    document.getElementById('user-input').focus();
}

// Send message/answer
async function sendMessage() {
    if (isProcessing) return;
    
    const userInput = document.getElementById('user-input');
    const message = userInput.value.trim();
    
    if (!message) return;
    
    if (!currentSessionId) {
        showError('Session not found. Please refresh the page.');
        return;
    }
    
    try {
        isProcessing = true;
        showLoading(true);
        
        // Add user message to chat
        addMessageToChat('user', message);
        
        // Clear input
        userInput.value = '';
        document.getElementById('send-btn').disabled = true;
        
        // Send to API
        const response = await fetch(`${API_BASE_URL}/sessions/${currentSessionId}/message`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ message: message })
        });
        
        if (!response.ok) {
            const errorData = await response.json();
            throw new Error(errorData.error || 'Failed to send message');
        }
        
        const data = await response.json();
        
        // Check if assessment is complete
        if (data.completed && data.risk_level) {
            // Always fetch authoritative assessment from GET endpoint to include justification
            await getRiskAssessment();
        } else if (data.next_question && data.next_question.question) {
            // Show next question
            displayQuestion(data.next_question);
            updateProgressFromState(data);
        } else if (data.next_question && data.next_question.type === 'complete') {
            // All questions done, get assessment
            await getRiskAssessment();
        } else {
            // Show bot response if available
            if (data.message) {
                addMessageToChat('bot', data.message);
            }
        }
        
    } catch (error) {
        console.error('Error sending message:', error);
        showError(error.message || 'Failed to send message. Please try again.');
    } finally {
        isProcessing = false;
        showLoading(false);
    }
}

// Get risk assessment
async function getRiskAssessment() {
    if (!currentSessionId) return;
    
    try {
        const response = await fetch(`${API_BASE_URL}/sessions/${currentSessionId}/assessment`);
        
        if (!response.ok) {
            throw new Error('Failed to get assessment');
        }
        
        const data = await response.json();
        
        if (data.completed && data.risk_level) {
            displayRiskAssessment(data);
        } else {
            // Trigger risk assessment if not done
            await triggerRiskAssessment();
        }
    } catch (error) {
        console.error('Error getting assessment:', error);
        showError('Failed to get risk assessment. Please try again.');
    }
}

// Trigger risk assessment (when all questions are complete)
async function triggerRiskAssessment() {
    if (!currentSessionId) return;
    
    try {
        // Send an empty message to trigger assessment
        const response = await fetch(`${API_BASE_URL}/sessions/${currentSessionId}/message`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ message: 'complete' })
        });
        
        if (!response.ok) {
            throw new Error('Failed to trigger assessment');
        }
        
        const data = await response.json();
        
        if (data.risk_level) {
            displayRiskAssessment(data);
        }
    } catch (error) {
        console.error('Error triggering assessment:', error);
    }
}

// Display risk assessment results
function displayRiskAssessment(data) {
    const questionContainer = document.getElementById('question-container');
    const inputContainer = document.getElementById('input-container');
    const assessmentContainer = document.getElementById('assessment-container');
    
    // Hide question and input
    questionContainer.style.display = 'none';
    inputContainer.style.display = 'none';
    
    // Show assessment
    assessmentContainer.style.display = 'block';
    
    // Set risk level
    const riskLevel = document.getElementById('risk-level');
    const riskLevelText = data.risk_level || 'Unknown';
    riskLevel.textContent = riskLevelText;
    riskLevel.className = 'fw-bold mb-0 risk-badge';
    
    // Set risk level color
    if (riskLevelText.toLowerCase() === 'low') {
        riskLevel.classList.add('risk-low');
    } else if (riskLevelText.toLowerCase() === 'medium') {
        riskLevel.classList.add('risk-medium');
    } else if (riskLevelText.toLowerCase() === 'high') {
        riskLevel.classList.add('risk-high');
    }
    
    // Set risk score
    document.getElementById('risk-score').textContent = data.risk_score || 0;
    
    // Set interventions
    const interventionsText = document.getElementById('interventions-text');
    const interventions = data.interventions || '';
    
    // Format interventions (handle JSON if needed)
    if (typeof interventions === 'string') {
        interventionsText.innerHTML = interventions
            ? `<p class="mb-0">${interventions.replace(/\n/g, '<br>')}</p>`
            : '<p class="mb-0 text-muted">No recommendations provided.</p>';
    } else {
        interventionsText.innerHTML = `<p class="mb-0">${JSON.stringify(interventions, null, 2)}</p>`;
    }
    
    // Update progress to 100%
    updateProgress({ current_id: totalQuestions, total_questions: totalQuestions, completed: true });
    
    // Scroll to assessment
    assessmentContainer.scrollIntoView({ behavior: 'smooth' });

    // Show justification if present
    const justificationText = document.getElementById('justification-text');
    if (justificationText) {
        const just = data.justification || '';
        if (typeof just === 'string') {
            justificationText.innerHTML = just ? `<p class="mb-0">${just.replace(/\n/g, '<br>')}</p>` : '<p class="mb-0 text-muted">No justification provided.</p>';
        } else {
            justificationText.innerHTML = `<pre class="mb-0">${JSON.stringify(just, null, 2)}</pre>`;
        }
    }

    // If server provided raw LLM response (debug), show a collapsible debug panel
    const rawLlmlContainerId = 'raw-llm-response';
    let rawContainer = document.getElementById(rawLlmlContainerId);
    if (!rawContainer) {
        const assessmentBody = document.querySelector('#assessment-container .card-body');
        if (assessmentBody) {
            rawContainer = document.createElement('div');
            rawContainer.id = rawLlmlContainerId;
            rawContainer.className = 'card bg-light border-0 rounded-3 p-3 mt-3';
            assessmentBody.appendChild(rawContainer);
        }
    }
    if (rawContainer) {
        const raw = data.raw_llm_response || data.raw_llm_response === 0 ? data.raw_llm_response : '';
        const snippet = data.llm_prompt_snippet || '';
        if (raw) {
            rawContainer.innerHTML = `
                <h6 class="text-muted mb-2">Raw LLM Response (debug)</h6>
                <pre class="small mb-2" style="max-height:220px;overflow:auto;">${escapeHtml(typeof raw === 'string' ? raw : JSON.stringify(raw, null, 2))}</pre>
                <details>
                    <summary class="small">Prompt snippet (first 2k chars)</summary>
                    <pre class="small" style="max-height:240px;overflow:auto;">${escapeHtml(snippet)}</pre>
                </details>`;
        } else {
            rawContainer.innerHTML = '';
        }
    }

    // Print to console for verification
    try {
        console.log('[ASSESSMENT] risk_level:', data.risk_level);
        console.log('[ASSESSMENT] risk_score:', data.risk_score);
        console.log('[ASSESSMENT] interventions:', typeof interventions === 'string' ? interventions : JSON.stringify(interventions));
        console.log('[ASSESSMENT] justification:', typeof data.justification === 'string' ? data.justification : JSON.stringify(data.justification));
    } catch (e) {
        // no-op
    }
}

// Add message to chat
function addMessageToChat(role, message) {
    const chatContainer = document.getElementById('chat-container');
    const messageDiv = document.createElement('div');
    messageDiv.className = `message message-${role}`;
    
    const avatar = document.createElement('div');
    avatar.className = 'avatar-circle me-2';
    
    if (role === 'bot') {
        avatar.innerHTML = '<i class="bi bi-robot"></i>';
        avatar.style.background = 'linear-gradient(135deg, #667eea 0%, #764ba2 100%)';
        avatar.style.color = 'white';
    } else {
        avatar.innerHTML = '<i class="bi bi-person-fill"></i>';
        avatar.style.background = '#e5e7eb';
        avatar.style.color = '#6b7280';
    }
    
    const content = document.createElement('div');
    content.className = 'message-content';
    content.textContent = message;
    
    messageDiv.appendChild(avatar);
    messageDiv.appendChild(content);
    
    chatContainer.appendChild(messageDiv);
    
    // Scroll to bottom
    chatContainer.scrollTop = chatContainer.scrollHeight;
}

// Escape HTML for safe rendering of raw debug strings
function escapeHtml(unsafe) {
    return String(unsafe)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#039;');
}

// Update progress bar
function updateProgress(progress) {
    if (!progress) return;
    
    const currentId = Math.max(0, progress.current_id || 0);
    const total = Math.max(1, progress.total_questions || totalQuestions);
    const rawPct = (currentId / total) * 100;
    const percentage = Math.max(0, Math.min(100, Math.round(rawPct)));
    
    const progressBar = document.getElementById('progress-bar');
    const progressText = document.getElementById('progress-text');
    
    progressBar.style.width = `${percentage}%`;
    progressText.textContent = `${percentage}%`;

    // Dynamic color: 0-33 red, 34-66 yellow, 67-100 green
    progressBar.classList.remove('bg-white', 'bg-danger', 'bg-warning', 'bg-success');
    if (percentage <= 33) {
        progressBar.classList.add('bg-danger');
    } else if (percentage <= 66) {
        progressBar.classList.add('bg-warning');
    } else {
        progressBar.classList.add('bg-success');
    }
}

// Update progress from state
function updateProgressFromState(data) {
    // Try to extract progress from response
    if (data.progress) {
        updateProgress(data.progress);
    } else if (data.next_question && data.next_question.question_id !== undefined) {
        const currentId = data.next_question.question_id + 1;
        updateProgress({ current_id: currentId, total_questions: totalQuestions });
    }
}

// Show loading spinner
function showLoading(show) {
    const loadingSpinner = document.getElementById('loading-spinner');
    const inputContainer = document.getElementById('input-container');
    
    if (show) {
        loadingSpinner.style.display = 'block';
        inputContainer.style.display = 'none';
    } else {
        loadingSpinner.style.display = 'none';
        inputContainer.style.display = 'block';
    }
}

// Show error message
function showError(message) {
    const chatContainer = document.getElementById('chat-container');
    const errorDiv = document.createElement('div');
    errorDiv.className = 'alert alert-danger alert-dismissible fade show';
    errorDiv.innerHTML = `
        <i class="bi bi-exclamation-triangle me-2"></i>
        ${message}
        <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
    `;
    chatContainer.appendChild(errorDiv);
    
    // Auto-dismiss after 5 seconds
    setTimeout(() => {
        errorDiv.remove();
    }, 5000);
}

// Start new session
async function startNewSession() {
    // Reset state
    currentSessionId = null;
    currentQuestion = null;
    
    // Clear chat
    document.getElementById('chat-container').innerHTML = '';
    
    // Hide assessment
    document.getElementById('assessment-container').style.display = 'none';
    
    // Show welcome message
    const chatContainer = document.getElementById('chat-container');
    chatContainer.innerHTML = `
        <div class="alert alert-info border-0 rounded-4 mb-3" role="alert">
            <i class="bi bi-info-circle me-2"></i>
            <strong>Welcome!</strong> Let's start your diabetes risk assessment. Please answer the questions as accurately as possible.
        </div>
    `;
    
    // Reset progress
    updateProgress({ current_id: 0, total_questions: totalQuestions });
    
    // Initialize new session
    await initializeApp();
}

// Health check
async function checkHealth() {
    try {
        const response = await fetch(`${API_BASE_URL}/health`);
        if (response.ok) {
            console.log('API is healthy');
        }
    } catch (error) {
        console.error('Health check failed:', error);
        showError('Cannot connect to the server. Please make sure the Flask API is running.');
    }
}

// Check API health on load
checkHealth();


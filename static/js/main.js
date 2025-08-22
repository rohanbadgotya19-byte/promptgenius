document.addEventListener('DOMContentLoaded', function() {
    // DOM elements
    const toolSelect = document.getElementById('toolSelect');
    const rawPrompt = document.getElementById('rawPrompt');
    const enhanceBtn = document.getElementById('enhanceBtn');
    const loadingSpinner = document.getElementById('loadingSpinner');
    const resultsSection = document.getElementById('resultsSection');
    const originalPrompt = document.getElementById('originalPrompt');
    const enhancedJson = document.getElementById('enhancedJson').querySelector('code');
    const selectedTool = document.getElementById('selectedTool');
    const copyBtn = document.getElementById('copyBtn');
    const errorAlert = document.getElementById('errorAlert');
    const errorMessage = document.getElementById('errorMessage');
    const successAlert = document.getElementById('successAlert');
    const successMessage = document.getElementById('successMessage');
    const darkModeToggle = document.getElementById('darkModeToggle');
    const darkModeIcon = document.getElementById('darkModeIcon');

    // Initialize dark mode
    let isDarkMode = true;
    updateDarkModeIcon();

    // Event listeners
    toolSelect.addEventListener('change', validateForm);
    rawPrompt.addEventListener('input', validateForm);
    enhanceBtn.addEventListener('click', enhancePrompt);
    copyBtn.addEventListener('click', copyToClipboard);
    darkModeToggle.addEventListener('click', toggleDarkMode);

    // Form validation
    function validateForm() {
        const isValid = toolSelect.value && rawPrompt.value.trim();
        enhanceBtn.disabled = !isValid;
    }

    // Show/hide alerts
    function showAlert(alertElement, messageElement, message) {
        messageElement.textContent = message;
        alertElement.classList.remove('d-none');
        setTimeout(() => {
            alertElement.classList.add('d-none');
        }, 5000);
    }

    function hideAlerts() {
        errorAlert.classList.add('d-none');
        successAlert.classList.add('d-none');
    }

    // Enhance prompt function
    async function enhancePrompt() {
        const prompt = rawPrompt.value.trim();
        const tool = toolSelect.value;

        if (!prompt || !tool) {
            showAlert(errorAlert, errorMessage, 'Please fill in all fields');
            return;
        }

        // Show loading state
        enhanceBtn.disabled = true;
        loadingSpinner.classList.remove('d-none');
        hideAlerts();

        try {
            const response = await fetch('/enhance', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    prompt: prompt,
                    tool: tool
                })
            });

            const data = await response.json();

            if (!response.ok) {
                throw new Error(data.error || 'Server error');
            }

            // Display results
            originalPrompt.textContent = data.original_prompt;
            enhancedJson.textContent = JSON.stringify(data.enhanced_json, null, 2);
;
            selectedTool.textContent = data.tool;
            
            resultsSection.classList.remove('d-none');
            showAlert(successAlert, successMessage, 'Prompt enhanced successfully!');

            // Scroll to results
            resultsSection.scrollIntoView({ behavior: 'smooth' });

        } catch (error) {
            console.error('Enhancement error:', error);
            showAlert(errorAlert, errorMessage, error.message || 'Failed to enhance prompt');
        } finally {
            // Hide loading state
            enhanceBtn.disabled = false;
            loadingSpinner.classList.add('d-none');
            validateForm(); // Re-validate to enable button if form is still valid
        }
    }

    // Format JSON with proper indentation
    function formatJson(jsonString) {
        try {
            const parsed = JSON.parse(jsonString);
            return JSON.stringify(parsed, null, 2);
        } catch (e) {
            return jsonString;
        }
    }

    // Copy to clipboard functionality
    async function copyToClipboard() {
        try {
            const textToCopy = enhancedJson.textContent;
            await navigator.clipboard.writeText(textToCopy);
            
            // Visual feedback
            const originalIcon = copyBtn.innerHTML;
            copyBtn.innerHTML = '<i class="fas fa-check"></i>';
            copyBtn.classList.add('btn-success');
            copyBtn.classList.remove('btn-outline-light');
            
            setTimeout(() => {
                copyBtn.innerHTML = originalIcon;
                copyBtn.classList.remove('btn-success');
                copyBtn.classList.add('btn-outline-light');
            }, 2000);
            
            showAlert(successAlert, successMessage, 'JSON copied to clipboard!');
        } catch (err) {
            console.error('Copy failed:', err);
            showAlert(errorAlert, errorMessage, 'Failed to copy to clipboard');
        }
    }

    // Dark mode toggle
    function toggleDarkMode() {
        isDarkMode = !isDarkMode;
        const html = document.documentElement;
        
        if (isDarkMode) {
            html.setAttribute('data-bs-theme', 'dark');
            localStorage.setItem("theme", "dark");
        } else {
            html.setAttribute('data-bs-theme', 'light');
            localStorage.setItem("theme", "light");
        }
    
        updateDarkModeIcon();
    }
    
    // Load saved theme on page load
    // Load saved theme on page load
window.addEventListener("DOMContentLoaded", () => {
    const savedTheme = localStorage.getItem("theme") || "dark"; // default dark
    isDarkMode = savedTheme === "dark";
    const html = document.documentElement;
    html.setAttribute('data-bs-theme', isDarkMode ? 'dark' : 'light');
    updateDarkModeIcon();
});

    

    function updateDarkModeIcon() {
        if (isDarkMode) {
            darkModeIcon.className = 'fas fa-sun';
        } else {
            darkModeIcon.className = 'fas fa-moon';
        }
    }

    // Add some visual enhancements
    function addInputAnimations() {
        rawPrompt.addEventListener('focus', function() {
            this.parentElement.classList.add('focused');
        });
        
        rawPrompt.addEventListener('blur', function() {
            this.parentElement.classList.remove('focused');
        });
        
        toolSelect.addEventListener('focus', function() {
            this.parentElement.classList.add('focused');
        });
        
        toolSelect.addEventListener('blur', function() {
            this.parentElement.classList.remove('focused');
        });
    }

    // Initialize animations
    addInputAnimations();

    // Add keyboard shortcuts
    document.addEventListener('keydown', function(e) {
        // Ctrl/Cmd + Enter to enhance
        if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
            if (!enhanceBtn.disabled) {
                enhancePrompt();
            }
        }
        
        // Ctrl/Cmd + C when results are visible to copy JSON
        if ((e.ctrlKey || e.metaKey) && e.key === 'c' && !resultsSection.classList.contains('d-none')) {
            if (document.activeElement !== rawPrompt) {
                e.preventDefault();
                copyToClipboard();
            }
        }
    });
});

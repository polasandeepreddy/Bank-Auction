document.addEventListener("DOMContentLoaded", () => {
    const createMicButton = () => {
        const micButton = document.createElement('button');
        micButton.classList.add('voice-mic');
        micButton.innerHTML = `<i class="fas fa-microphone"></i><div class="waveform"></div>`;
        return micButton;
    };

    document.querySelectorAll("input[type='text'], textarea").forEach((field) => {
        field.addEventListener('focus', () => {
            if (!field.parentElement.querySelector('.voice-mic')) {
                const mic = createMicButton();
                mic.onclick = () => {
                    mic.classList.toggle('listening');
                    // 🎤 Start voice recognition here if needed
                };
                field.parentElement.appendChild(mic);
            }
        });
    });
});

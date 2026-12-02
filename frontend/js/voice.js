/* ============================================================================
   Voice & Audio Accessibility Module (Web Speech API)
   Supports Telugu (te-IN), Hindi (hi-IN), and English (en-IN) with natural
   calm speed, clear Play/Stop toggling, and graceful fallback when a voice
   is unavailable on the device.
   ============================================================================ */

(function () {
  const LANG_LOCALE = {
    te: "te-IN",
    hi: "hi-IN",
    en: "en-IN",
  };

  let activeButton = null;

  function findBestVoice(langCode) {
    if (!("speechSynthesis" in window)) return null;
    const voices = window.speechSynthesis.getVoices() || [];
    if (!voices.length) return null;

    const targetLocale = LANG_LOCALE[langCode] || "en-IN";
    const prefix = langCode.toLowerCase();

    return (
      voices.find((v) => v.lang && v.lang.toLowerCase() === targetLocale.toLowerCase()) ||
      voices.find((v) => v.lang && v.lang.toLowerCase().startsWith(prefix)) ||
      voices.find((v) => v.lang && v.lang.toLowerCase().startsWith("en-in")) ||
      voices.find((v) => v.lang && v.lang.toLowerCase().startsWith("en")) ||
      voices[0]
    );
  }

  function clearActiveButton() {
    if (activeButton) {
      activeButton.classList.remove("speaking");
      const labelEl = activeButton.querySelector(".speak-label");
      if (labelEl && activeButton.dataset.defaultLabel) {
        labelEl.textContent = activeButton.dataset.defaultLabel;
      }
      activeButton = null;
    }
  }

  function stopSpeaking() {
    if ("speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
    clearActiveButton();
  }

  function speakText(text, langCode, buttonEl) {
    if (!text || !text.trim()) return;

    // Toggle off if tapping the currently speaking button
    if (buttonEl && activeButton === buttonEl) {
      stopSpeaking();
      return;
    }

    stopSpeaking();

    if (!("speechSynthesis" in window)) {
      if (window.showBanner) {
        window.showBanner("Voice reading is not supported in this browser, but all advice is shown clearly on screen.", false);
      }
      return;
    }

    const utterance = new SpeechSynthesisUtterance(text);
    const chosenLang = langCode || (window.AppState && window.AppState.lang) || "en";
    utterance.lang = LANG_LOCALE[chosenLang] || "en-IN";
    utterance.rate = 0.92; // Calm, easy-to-follow pace for farmers
    utterance.pitch = 1.0;

    const voice = findBestVoice(chosenLang);
    if (voice) {
      utterance.voice = voice;
    }

    if (buttonEl) {
      activeButton = buttonEl;
      buttonEl.classList.add("speaking");
      const labelEl = buttonEl.querySelector(".speak-label");
      if (labelEl) {
        buttonEl.dataset.defaultLabel = labelEl.textContent;
        labelEl.textContent = window.t("stopListening");
      }
    }

    utterance.onend = clearActiveButton;
    utterance.onerror = clearActiveButton;

    window.speechSynthesis.speak(utterance);
  }

  // Ensure voices are preloaded on browsers that populate asynchronously
  if ("speechSynthesis" in window && window.speechSynthesis.onvoiceschanged !== undefined) {
    window.speechSynthesis.onvoiceschanged = function () {
      window.speechSynthesis.getVoices();
    };
  }

  window.VoiceAssistant = {
    speak: speakText,
    stop: stopSpeaking,
    speakerIconSvg:
      '<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"></polygon><path d="M15.54 8.46a5 5 0 0 1 0 7.07"></path><path d="M19.07 4.93a10 10 0 0 1 0 14.14"></path></svg>',
  };
})();

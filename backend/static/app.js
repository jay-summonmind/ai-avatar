const form = document.getElementById("ask-form");
const imageInput = document.getElementById("image-input");
const questionInput = document.getElementById("question-input");
const statusEl = document.getElementById("status");
const answerText = document.getElementById("answer-text");
const audioPlayer = document.getElementById("audio-player");
const previewImage = document.getElementById("preview-image");
const videoPlayer = document.getElementById("video-player");
const submitBtn = document.getElementById("submit-btn");

let visemeTimeline = [];
let visemeIndex = 0;
let visemeAnimId = null;

function startVisemeSync() {
  if (visemeAnimId) return;
  const tick = () => {
    if (!audioPlayer.paused && visemeTimeline.length) {
      const t = audioPlayer.currentTime;
      while (visemeIndex < visemeTimeline.length - 1 && t > visemeTimeline[visemeIndex].end) {
        visemeIndex += 1;
      }
      const current = visemeTimeline[visemeIndex];
    }
    visemeAnimId = requestAnimationFrame(tick);
  };
  visemeAnimId = requestAnimationFrame(tick);
}

function stopVisemeSync() {
  if (visemeAnimId) {
    cancelAnimationFrame(visemeAnimId);
    visemeAnimId = null;
  }
  visemeIndex = 0;
}

imageInput.addEventListener("change", () => {
  const file = imageInput.files?.[0];
  if (!file) return;
  previewImage.src = URL.createObjectURL(file);
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();

  const file = imageInput.files?.[0];
  const question = questionInput.value.trim();

  if (!file || !question) {
    statusEl.textContent = "Please upload an image and enter a question.";
    return;
  }

  statusEl.textContent = "Generating response...";
  submitBtn.disabled = true;
  visemeTimeline = [];
  visemeIndex = 0;
  audioPlayer.pause();
  audioPlayer.currentTime = 0;
  audioPlayer.removeAttribute("src");
  audioPlayer.load();
  videoPlayer.pause();
  videoPlayer.removeAttribute("src");
  videoPlayer.load();

  const formData = new FormData();
  formData.append("image", file);
  formData.append("question", question);

  try {
    const response = await fetch("/api/ask", {
      method: "POST",
      body: formData,
    });

    if (!response.ok) {
      let message = "Request failed";
      try {
        const err = await response.json();
        message = err.detail || message;
      } catch (parseError) {
        const text = await response.text();
        if (text) message = text;
      }
      throw new Error(message);
    }

    const data = await response.json();

    answerText.textContent = data.answer || "No answer";
    // Wait one frame so text is painted before starting audio + lipsync.
    await new Promise((resolve) => requestAnimationFrame(resolve));

    if (data.viseme_url) {
      const visemeResponse = await fetch(data.viseme_url);
      if (visemeResponse.ok) {
        const visemeData = await visemeResponse.json();
        visemeTimeline = visemeData.phonemes || [];
      }
    }

    if (data.video_url) {
      videoPlayer.src = data.video_url;
      videoPlayer.load();
      videoPlayer.play().catch(() => {});
    } else {
      audioPlayer.src = data.audio_url;
      audioPlayer.load();
      audioPlayer.play().catch(() => {});
    }

    statusEl.textContent = "Done!";
  } catch (error) {
    statusEl.textContent = `Error: ${error.message}`;
  } finally {
    submitBtn.disabled = false;
  }
});

audioPlayer.addEventListener("play", startVisemeSync);
audioPlayer.addEventListener("pause", stopVisemeSync);
audioPlayer.addEventListener("ended", stopVisemeSync);

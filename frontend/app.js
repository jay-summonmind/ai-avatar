const form = document.getElementById("ask-form");
const imageInput = document.getElementById("image-input");
const questionInput = document.getElementById("question-input");
const statusEl = document.getElementById("status");
const previewImage = document.getElementById("preview-image");
const answerText = document.getElementById("answer-text");
const audioPlayer = document.getElementById("audio-player");
const videoPlayer = document.getElementById("video-player");
const submitBtn = document.getElementById("submit-btn");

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

  const formData = new FormData();
  formData.append("image", file);
  formData.append("question", question);

  try {
    const response = await fetch("/api/ask", {
      method: "POST",
      body: formData,
    });

    if (!response.ok) {
      const err = await response.json();
      throw new Error(err.detail || "Request failed");
    }

    const data = await response.json();

    answerText.textContent = data.answer || "No answer";
    // Ensure text renders before audio starts.
    await new Promise((resolve) => requestAnimationFrame(resolve));
    audioPlayer.src = data.audio_url;
    videoPlayer.src = data.video_url;
    if (data.audio_url) {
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

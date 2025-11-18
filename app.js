document.addEventListener("DOMContentLoaded", () => {
  const chatHistory = document.getElementById("chat-history");
  const questionInput = document.getElementById("question-input");
  const sendButton = document.getElementById("send-button");
  const fileInput = document.getElementById("file-input");
  const uploadButton = document.getElementById("upload-button");
  const uploadStatus = document.getElementById("upload-status");
  const fileNameDisplay = document.getElementById("file-name-display");

  //Елементи картки кандидата
  const candidateCard = document.getElementById("candidate-card");
  const cName = document.getElementById("c-name");
  const cEmail = document.getElementById("c-email");
  const cExp = document.getElementById("c-exp");
  const cSkills = document.getElementById("c-skills");

  const UPLOAD_URL = "/upload";
  const QUERY_URL = "/query";

  fileInput.addEventListener("change", () => {
    if (fileInput.files.length > 0) {
      fileNameDisplay.textContent = fileInput.files[0].name;
    } else {
      fileNameDisplay.textContent = "No file chosen";
    }
  });

  uploadButton.addEventListener("click", async () => {
    const file = fileInput.files[0];
    if (!file) {
      uploadStatus.textContent = "⚠️ Please select a resume file first.";
      return;
    }

    //UI Update: Start Loading
    uploadButton.disabled = true;
    uploadButton.textContent = "Analyzing...";
    uploadStatus.textContent =
      "Reading document (OCR) & Extracting entities...";
    candidateCard.style.display = "none";

    const formData = new FormData();
    formData.append("file", file);

    try {
      const response = await fetch(UPLOAD_URL, {
        method: "POST",
        body: formData,
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.message || "Server error");

      // UI Update: Success
      uploadStatus.textContent = "✅ Analysis Complete!";
      questionInput.disabled = false;
      sendButton.disabled = false;
      uploadButton.textContent = "Analyze Another";
      addMessage(
        "I've analyzed the resume. You can now ask specific questions.",
        "bot"
      );

      // Картка даних
      if (data.extracted_data) {
        const info = data.extracted_data;

        // 1. Текст
        cName.textContent = info.name || "Unknown Candidate";
        cEmail.textContent = info.email || "Not found";
        cExp.textContent =
          info.years_of_experience !== null ? info.years_of_experience : "?";

        // 2. Скіли
        cSkills.innerHTML = "";
        if (info.skills && info.skills.length > 0) {
          info.skills.forEach((skill) => {
            const tag = document.createElement("span");
            tag.className = "skill-tag";
            tag.textContent = skill;
            cSkills.appendChild(tag);
          });
        } else {
          cSkills.textContent = "No skills detected.";
        }

        // 3. Показуємо картку
        candidateCard.style.display = "block";
      }
    } catch (error) {
      console.error(error);
      uploadStatus.textContent = `❌ Error: ${error.message}`;
    } finally {
      uploadButton.disabled = false;
    }
  });

  // Chat Logic
  const handleSendQuery = async () => {
    const question = questionInput.value;
    if (!question) return;

    addMessage(question, "user");
    questionInput.value = "";

    // Ефект "друкування"
    const loadingId = addMessage("...", "bot");

    try {
      const response = await fetch(QUERY_URL, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: question }),
      });
      const data = await response.json();

      // Знаходимо повідомлення з "..." і замінюємо текст
      const loadingMsg = document.querySelector(`[data-id="${loadingId}"]`);
      if (loadingMsg)
        loadingMsg.textContent = data.answer || "No answer generated.";
    } catch (error) {
      const loadingMsg = document.querySelector(`[data-id="${loadingId}"]`);
      if (loadingMsg) loadingMsg.textContent = "Error: " + error.message;
    }
  };

  // Helper to add messages with ID (for updating later)
  function addMessage(text, sender) {
    const div = document.createElement("div");
    div.classList.add("message", sender);
    div.textContent = text;

    // Генеруємо ID для повідомлення (щоб потім знайти "...")
    const msgId = Date.now();
    div.setAttribute("data-id", msgId);

    chatHistory.appendChild(div);
    chatHistory.scrollTop = chatHistory.scrollHeight;
    return msgId;
  }

  sendButton.addEventListener("click", handleSendQuery);
  questionInput.addEventListener("keypress", (e) => {
    if (e.key === "Enter") handleSendQuery();
  });
});

document.addEventListener("DOMContentLoaded", () => {
  const chatHistory = document.getElementById("chat-history");
  const questionInput = document.getElementById("question-input");
  const sendButton = document.getElementById("send-button");

  const pdfInput = document.getElementById("pdf-input");
  const uploadButton = document.getElementById("upload-button");
  const uploadStatus = document.getElementById("upload-status");
  const fileNameDisplay = document.getElementById("file-name-display");

  const UPLOAD_URL = "/upload";
  const QUERY_URL = "/query";

  // Оновлюємо ім'я файлу, коли його обрали
  pdfInput.addEventListener("change", () => {
    if (pdfInput.files.length > 0) {
      fileNameDisplay.textContent = pdfInput.files[0].name;
    } else {
      fileNameDisplay.textContent = "No file chosen";
    }
  });

  // --- 1. Логіка завантаження PDF ---
  uploadButton.addEventListener("click", async () => {
    const file = pdfInput.files[0];
    if (!file) {
      uploadStatus.textContent = "Error: please select a file.";
      return;
    }

    uploadButton.disabled = true;
    uploadStatus.textContent =
      "Uploading and indexing... this may take a moment...";

    const formData = new FormData();
    formData.append("file", file);

    try {
      const response = await fetch(UPLOAD_URL, {
        method: "POST",
        body: formData,
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.message || "Unknown server error");
      }

      uploadStatus.textContent = `Status: ${data.message}. You can now ask questions.`;
      questionInput.disabled = false;
      sendButton.disabled = false;
      addMessage("I am ready to answer questions about your PDF.", "bot");
    } catch (error) {
      console.error("Error uploading PDF:", error);
      uploadStatus.textContent = `Error: ${error.message}`;
    } finally {
      uploadButton.disabled = false;
    }
  });

  // --- 2. Логіка чату ---
  const handleSendQuery = async () => {
    const question = questionInput.value;
    if (!question) return;

    addMessage(question, "user");
    questionInput.value = "";
    addMessage("...", "bot");

    try {
      const response = await fetch(QUERY_URL, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: question }),
      });

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(
          errorData.answer || `HTTP error! status: ${response.status}`
        );
      }

      const data = await response.json();
      updateLastMessage(data.answer);
    } catch (error) {
      console.error("Error querying API:", error);
      updateLastMessage(`Error: ${error.message}`, "error");
    }
  };

  // --- Допоміжні функції ---
  function addMessage(text, sender) {
    const messageElement = document.createElement("div");
    messageElement.classList.add("message", sender);
    messageElement.textContent = text;
    chatHistory.appendChild(messageElement);
    chatHistory.scrollTop = chatHistory.scrollHeight;
  }

  function updateLastMessage(text, type = "bot") {
    const lastMessage = chatHistory.lastChild;
    if (lastMessage && lastMessage.textContent === "...") {
      lastMessage.textContent = text;
      lastMessage.className = `message ${type}`;
    }
  }

  // --- Налаштовуємо кнопки ---
  sendButton.addEventListener("click", handleSendQuery);
  questionInput.addEventListener("keypress", (event) => {
    if (event.key === "Enter") {
      handleSendQuery();
    }
  });
});

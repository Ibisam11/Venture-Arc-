const form = document.getElementById("loginForm");
const msg = document.getElementById("message");

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  msg.textContent = "";

  const email = document.getElementById("email").value.trim();
  const password = document.getElementById("password").value;

  if (!email || !password) {
    msg.textContent = "Enter your email and password.";
    return;
  }

  try {
    const res = await fetch("/api/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password })
    });
    const data = await res.json();

    if (!res.ok) {
      msg.textContent = data.detail || "Login failed.";
      return;
    }

    sessionStorage.setItem("token", data.token);
    sessionStorage.setItem("role", data.role);

    location.href = data.role === "founder" ? "founders.html" : "investor-dashboard.html";
  } catch (err) {
    msg.textContent = "Could not reach the server. Try again.";
  }
});
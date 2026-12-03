function togglePassword(inputId, button) {

    const passwordInput = document.getElementById(inputId);

    if (passwordInput.type === "password") {
        passwordInput.type = "text";
        button.innerHTML = "🙈";
    } else {
        passwordInput.type = "password";
        button.innerHTML = "👁";
    }

}
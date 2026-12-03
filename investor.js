function loginInvestor() {
    window.location.href = " investor.html"
}
const loginForm = document.getElementById("loginForm");

loginForm.addEventListener("submit", function(event) {

    event.preventDefault();

    const email = document.getElementById("email").value;
    const password = document.getElementById("password").value;
    const userType = document.getElementById("userType").value;

    if (!email || !password || !userType) {
        alert("Please fill in all fields");
        return;
    }

    if (userType === "investor") {

        window.location.href = "investor.html";

    } 
    
    else if (userType === "startup") {

        window.location.href = "startup.html";

    }

});
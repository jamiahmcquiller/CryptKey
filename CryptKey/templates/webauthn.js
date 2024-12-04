// When the page loads, request WebAuthn authentication
document.getElementById("login-form").addEventListener("submit", async function (event) {
    event.preventDefault(); // Prevent form submission

    try {
        // Fetch WebAuthn authentication options from the server
        const response = await fetch("/api/webauthn/authenticate", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                // You can send other necessary data here (if needed)
            })
        });

        const data = await response.json();

        // Log the server response to ensure it contains the expected fields
        console.log("Server response:", data);

        const challenge = data.challenge; // This should come from the server
        if (!challenge) {
            throw new Error("Challenge missing in the server response.");
        }

        // Ensure the challenge is base64url-encoded (not base64)
        const decodedChallenge = Uint8Array.from(atob(challenge.replace(/-/g, '+').replace(/_/g, '/')), c => c.charCodeAt(0));

        // Start WebAuthn authentication
        const credential = await navigator.credentials.get({
            publicKey: {
                challenge: decodedChallenge,
                allowCredentials: data.allowCredentials, // An array of existing credentials (if needed)
                timeout: 60000, // Timeout for authentication
                userVerification: "required" // Enforce user verification (e.g., fingerprint, face ID)
            }
        });

        // Log the credential object to check what was returned
        console.log("Credential object:", credential);

        // Send the credential data back to the server for verification
        const verificationResponse = await fetch("/api/webauthn/verify", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                id: credential.id,
                rawId: arrayBufferToBase64(credential.rawId),
                response: {
                    clientDataJSON: arrayBufferToBase64(credential.response.clientDataJSON),
                    authenticatorData: arrayBufferToBase64(credential.response.authenticatorData),
                    signature: arrayBufferToBase64(credential.response.signature),
                    userHandle: arrayBufferToBase64(credential.response.userHandle),
                }
            })
        });

        const verifyData = await verificationResponse.json();
        console.log("Verification response:", verifyData); // Log verification response

        if (verifyData.success) {
            // Redirect to the user's dashboard or other page
            window.location.href = verifyData.redirect_url;
        } else {
            alert("Authentication failed: " + (verifyData.error || "Unknown error"));
        }

    } catch (error) {
        console.error("Error during authentication:", error);
        alert("Authentication failed: " + error.message);
    }
});

// Helper function to convert ArrayBuffer to base64
function arrayBufferToBase64(buffer) {
    return btoa(String.fromCharCode.apply(null, new Uint8Array(buffer)));
}

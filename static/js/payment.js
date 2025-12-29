document.addEventListener("DOMContentLoaded", function () {
    // 1. Get PNR and Amount from URL
    const params = new URLSearchParams(window.location.search);
    const pnr = params.get('pnr');
    const amount = params.get('amount');

    if (!pnr || !amount) {
        alert("Invalid payment details. Redirecting home.");
        window.location.href = "/";
        return;
    }

    document.getElementById("pay-pnr").innerText = pnr;
    document.getElementById("pay-amount").innerText = parseFloat(amount).toFixed(2);

    // 2. Handle Payment
    const form = document.getElementById("payment-form");
    form.addEventListener("submit", async function (e) {
        e.preventDefault(); // Stop form from submitting traditionally

        const btn = form.querySelector("button");
        btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Processing...';
        btn.disabled = true;

        // 3. Call the *new* confirm payment API
        try {
            const res = await fetch("/api/confirm_payment", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ pnr: pnr })
            });

            const data = await res.json();

            if (res.ok && data.success) {
                // Simulate Bank Delay
                btn.innerHTML = '<i class="fas fa-check-circle"></i> Payment Successful!';
                btn.style.background = 'var(--color-accent-green)';
                setTimeout(() => {
                    // Redirect to the Final Ticket Page
                    window.location.href = `/seat-booking?pnr=${pnr}`;
                }, 2000);
            } else {
                alert("Payment failed or booking expired: " + data.message);
                btn.innerHTML = 'Pay Securely <i class="fas fa-lock" style="margin-left:8px;"></i>';
                btn.disabled = false;
            }

        } catch (err) {
            console.error("Payment Error:", err);
            alert("A network error occurred.");
            btn.innerHTML = 'Pay Securely <i class="fas fa-lock" style="margin-left:8px;"></i>';
            btn.disabled = false;
        }
    });
});
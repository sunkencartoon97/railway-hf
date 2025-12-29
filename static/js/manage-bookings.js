function cancelTicket(pnr) {
    if (!confirm("Are you sure you want to cancel this booking? This action cannot be undone.")) {
        return;
    }

    fetch("/api/cancel_ticket", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ pnr_number: pnr })
    })
    .then(res => res.json())
    .then(data => {
        if (data.success) {
            alert("Booking Cancelled Successfully.");
            location.reload(); // Reload to show updated status
        } else {
            alert("Error: " + data.message);
        }
    })
    .catch(err => console.error(err));
}
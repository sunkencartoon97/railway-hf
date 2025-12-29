document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById('pnr-form');
    if (!form) return;

    const input = document.getElementById('pnr-input');
    const resultsContainer = document.getElementById('pnr-result');
    const resultsContent = document.getElementById('pnr-result-content');

    form.onsubmit = async (e) => {
        e.preventDefault();
        resultsContainer.style.display = 'block';
        resultsContent.style.textAlign = 'center';
        resultsContent.innerHTML = `<i class="fas fa-spinner fa-spin"></i> Loading PNR Status...`;
        
        const pnr = input.value.trim();
        if (!pnr) {
            resultsContent.innerHTML = `<p style="color: var(--color-accent-red);">Please enter a PNR number.</p>`;
            return;
        }

        try {
            const res = await fetch(`/api/pnr_status?pnr=${pnr}`);
            const data = await res.json();

            if (data.success && data.details.length > 0) {
                // Build the results HTML
                let passengersHTML = '';
                data.details.forEach((p, index) => {
                    let statusTag = 'tag wl';
                    if (p.ticket_status === 'CNF') statusTag = 'tag cnf';
                    else if (p.ticket_status === 'RAC') statusTag = 'tag rac';
                    else if (p.ticket_status === 'CANCELLED') statusTag = 'tag can';

                    passengersHTML += `
                        <tr style="background: rgba(13, 18, 28, 0.5); border-bottom: 1px solid var(--color-border-glass);">
                            <td style="padding: 0.75rem; color: var(--color-text-primary);">${index + 1}</td>
                            <td style="padding: 0.75rem; color: var(--color-text-primary);">${p.passenger_name}</td>
                            <td style="padding: 0.75rem;"><span class="${statusTag}">${p.ticket_status}</span></td>
                            <td style="padding: 0.75rem; color: var(--color-text-primary);">${p.coach_name || '--'} / ${p.seat_number || '--'}</td>
                        </tr>
                    `;
                });

                const booking = data.details[0];
                resultsContent.style.textAlign = 'left';
                resultsContent.innerHTML = `
                    <h2 style="color:var(--color-text-primary); margin-bottom: 1.5rem; border-bottom:1px solid var(--color-border-glass); padding-bottom:1rem;">
                        Status for PNR: ${booking.pnr_number}
                    </h2>
                    <div style="display:grid; grid-template-columns: 1fr 1fr; gap: 1.5rem; margin-bottom: 1.5rem;">
                        <div>
                            <div class="label">Train</div>
                            <div class="value" style="font-size:1rem; color:var(--color-text-primary);">${booking.train_name} (#${booking.train_number})</div>
                        </div>
                        <div>
                            <div class="label">Date</div>
                            <div class="value" style="font-size:1rem; color:var(--color-text-primary);">${booking.journey_date}</div>
                        </div>
                        <div>
                            <div class="label">Schedule</div>
                            <div class="value" style="font-size:1rem; color:var(--color-text-primary);">${booking.departure_time} - ${booking.arrival_time}</div>
                        </div>
                        <div>
                            <div class="label">Booking Status</div>
                            <div class="value" style="font-size:1rem; color:var(--color-text-primary);">${booking.booking_status}</div>
                        </div>
                    </div>
                    <h3 style="color:var(--color-text-primary); margin-bottom: 1rem; font-size: 1.1rem;">Passenger List</h3>
                    <table style="width:100%; border-collapse: collapse;">
                        <thead style="text-align:left; font-size: 0.8rem; color: var(--color-text-secondary);">
                            <tr>
                                <th style="padding: 0.5rem;">#</th>
                                <th style="padding: 0.5rem;">Name</th>
                                <th style="padding: 0.5rem;">Status</th>
                                <th style="padding: 0.5rem;">Seat</th>
                            </tr>
                        </thead>
                        <tbody>${passengersHTML}</tbody>
                    </table>
                `;
            } else {
                resultsContent.style.textAlign = 'center';
                resultsContent.innerHTML = `<p style="color: var(--color-accent-red);">${data.message}</p>`;
            }
        } catch (err) {
            resultsContent.style.textAlign = 'center';
            resultsContent.innerHTML = `<p style="color: var(--color-accent-red);">Error: Could not connect to server.</p>`;
        }
    }
});
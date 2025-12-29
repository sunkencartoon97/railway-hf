document.getElementById('register-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const btn = e.target.querySelector('button');
    const msg = document.getElementById('error-msg');
    
    // GET TOKEN
    const csrfToken = document.querySelector('meta[name="csrf-token"]').getAttribute('content');

    btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Creating...';
    btn.disabled = true;
    msg.style.display = 'none';

    try {
        const res = await fetch('/api/register', {
            method: 'POST',
            headers: { 
                'Content-Type': 'application/json',
                'X-CSRFToken': csrfToken // <--- SECURITY HEADER
            },
            body: JSON.stringify({
                username: document.getElementById('username').value,
                email: document.getElementById('email').value,
                password: document.getElementById('password').value
            })
        });

        const data = await res.json();
        if (data.success) {
            window.location.href = '/login';
        } else {
            msg.textContent = data.message;
            msg.style.display = 'block';
            btn.innerHTML = 'Create Account <i class="fas fa-check"></i>';
            btn.disabled = false;
        }
    } catch (error) {
        msg.textContent = "Server Error. Try again.";
        msg.style.display = 'block';
        btn.disabled = false;
    }
});
(function() {
    var account = document.getElementById('account');
    var password = document.getElementById('password');
    var errorBox = document.getElementById('loginError');
    var loginBtn = document.getElementById('loginBtn');
    var pwdToggle = document.getElementById('pwdToggle');
    var rememberAccount = document.getElementById('rememberAccount');

    var savedAccount = localStorage.getItem('savedLoginAccount');
    if (savedAccount) {
        account.value = savedAccount;
        rememberAccount.checked = true;
    }

    const eyeIcon = `<svg xmlns="http://w3.org" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M2 12s3-7 10-7 10 7 10 7-3 7-10 7-10-7-10-7Z"/><circle cx="12" cy="12" r="3"/></svg>`;

    const eyeSlashIcon = `<svg xmlns="http://w3.org" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M9.88 9.88a3 3 0 1 0 4.24 4.24"/><path d="M10.73 5.08A10.43 10.43 0 0 1 12 5c7 0 10 7 10 7a13.16 13.16 0 0 1-1.67 2.68"/><path d="M6.61 6.61A13.526 13.526 0 0 0 2 12s3 7 10 7a9.74 9.74 0 0 0 5.39-1.61"/><line x1="2" x2="22" y1="2" y2="22"/></svg>`;

    pwdToggle.addEventListener('click', function() {
        var isHidden = password.type === 'password';
        password.type = isHidden ? 'text' : 'password';
        pwdToggle.innerHTML = isHidden ? eyeSlashIcon : eyeIcon;
    });

    function showError(msg) {
        errorBox.textContent = msg;
        errorBox.style.display = 'flex';
    }

    function doLogin() {
        errorBox.style.display = 'none';
        var acc = account.value.trim();
        var pwd = password.value;
        if (!acc || !pwd) {
            showError('請輸入帳號與密碼');
            return;
        }
        loginBtn.disabled = true;
        loginBtn.textContent = '登入中...';

        fetch('/api/login/', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ account: acc, password: pwd })
        })
        .then(function(r) { return r.json().then(function(d) { return { ok: r.ok, d: d }; }); })
        .then(function(res) {
            if (res.ok && res.d.redirect_url) {
                if (rememberAccount.checked) localStorage.setItem('savedLoginAccount', acc);
                else localStorage.removeItem('savedLoginAccount');
                window.location.href = res.d.redirect_url;
            } else {
                var msg = res.d['錯誤訊息'] || '登入失敗，請稍後再試';
                showError(typeof msg === 'object' ? JSON.stringify(msg) : msg);
                loginBtn.disabled = false;
                loginBtn.textContent = '登入系統';
            }
        })
        .catch(function() {
            showError('無法連線至伺服器，請確認網路狀態');
            loginBtn.disabled = false;
            loginBtn.textContent = '登入系統';
        });
    }

    loginBtn.addEventListener('click', doLogin);
    password.addEventListener('keydown', function(e) {
        if (e.key === 'Enter') doLogin();
    });
    account.addEventListener('keydown', function(e) {
        if (e.key === 'Enter') password.focus();
    });

    var registerModal = document.getElementById('registerModal');
    var openRegister = document.getElementById('openRegisterModal');
    var closeRegister = document.getElementById('closeRegisterModal');
    var registerForm = document.getElementById('registerForm');
    var registerError = document.getElementById('registerError');
    var regRole = document.getElementById('reg_role');
    var classGroup = document.getElementById('classGroup');
    var studentIdGroup = document.getElementById('studentIdGroup');
    var programGroup = document.getElementById('programGroup');

    function showRegisterError(msg) {
        registerError.textContent = msg;
        registerError.style.display = 'flex';
    }

    function closeRegisterModal() {
        registerModal.style.display = 'none';
        registerError.style.display = 'none';
    }

    openRegister.addEventListener('click', function() {
        registerModal.style.display = 'flex';
    });
    closeRegister.addEventListener('click', closeRegisterModal);
    registerModal.addEventListener('click', function(e) {
        if (e.target === registerModal) closeRegisterModal();
    });
    regRole.addEventListener('change', function() {
        var isTeacher = regRole.value === 'teacher';
        classGroup.style.display = isTeacher ? 'none' : 'block';
        studentIdGroup.style.display = isTeacher ? 'none' : 'block';
        programGroup.style.display = isTeacher ? 'none' : 'block';
    });
    registerForm.addEventListener('submit', function(e) {
        e.preventDefault();
        registerError.style.display = 'none';
        var data = {};
        new FormData(registerForm).forEach(function(value, key) {
            if (key !== 'csrfmiddlewaretoken') data[key] = value;
        });
        var csrf = registerForm.querySelector('[name=csrfmiddlewaretoken]');
        fetch(registerForm.action, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': csrf ? csrf.value : ''
            },
            body: JSON.stringify(data)
        })
        .then(function(r) { return r.json().then(function(d) { return { ok: r.ok, d: d }; }); })
        .then(function(res) {
            if (res.ok) {
                alert(res.d.message || '註冊成功！請重新登入。');
                closeRegisterModal();
                registerForm.reset();
                account.value = res.d.username || data.username || '';
            } else {
                var msg = res.d['錯誤訊息'] || '註冊失敗，請重試。';
                if (typeof msg === 'object') {
                    msg = Object.keys(msg).map(function(k) {
                        var value = msg[k];
                        return Array.isArray(value) ? value.join('、') : value;
                    }).join('；');
                }
                showRegisterError(msg);
            }
        })
        .catch(function() {
            showRegisterError('網路錯誤，請稍後再試。');
        });
    });
})();

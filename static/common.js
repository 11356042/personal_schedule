function getCsrfToken() {
    const name = 'csrftoken';
    const cookies = document.cookie.split(';');
    for (let c of cookies) {
        const [key, val] = c.trim().split('=');
        if (key === name) return decodeURIComponent(val);
    }
    return '';
}

function cfToast(msg, duration) {
    var toast = document.getElementById('cfToast') || document.getElementById('toast');
    if (!toast) return;
    toast.textContent = msg;
    toast.classList.add('show');
    setTimeout(function() { toast.classList.remove('show'); }, duration || 2500);
}

function showToast(msg, duration) {
    cfToast(msg, duration);
}

function showAlertModal(msg) {
    let overlay = document.getElementById('alert-overlay');
    if (!overlay) {
        overlay = document.createElement('div');
        overlay.id = 'alert-overlay';
        overlay.className = 'alert-overlay';
        overlay.innerHTML = '<div class="alert-box"><p id="alert-msg"></p><button type="button" onclick="document.getElementById(\'alert-overlay\').classList.remove(\'show\')">確認</button></div>';
        document.body.appendChild(overlay);
    }
    overlay.querySelector('#alert-msg').textContent = msg;
    requestAnimationFrame(function() { overlay.classList.add('show'); });
}

var WEEKDAY_NAMES = ['星期一', '星期二', '星期三', '星期四', '星期五', '星期六', '星期日'];

function escapeHtml(str) {
    var div = document.createElement('div');
    div.textContent = str == null ? '' : String(str);
    return div.innerHTML;
}

var cfEscape = escapeHtml;

function cfBuildGridBody(periodCount) {
    var html = '';
    for (var p = 1; p <= periodCount; p++) {
        html += "<tr><th class='period-col num'>" + p + '</th>';
        for (var d = 1; d <= 5; d++) {
            html += "<td data-weekday='" + d + "' data-period='" + p + "'></td>";
        }
        html += '</tr>';
    }
    return html;
}

function cfRenderCells(cells, options) {
    options = options || {};
    var showTeacher = options.showTeacher !== false;
    var showLocation = options.showLocation !== false;
    document.querySelectorAll('.cf-tt-table tbody td[data-weekday]').forEach(function(td) {
        td.innerHTML = '';
        td.classList.remove('cf-slot-preview', 'cf-slot-conflict');
    });
    cells.forEach(function(cell) {
        if (cell.course_type === 'office') return;
        var td = document.querySelector(
            ".cf-tt-table tbody td[data-weekday='" + cell.weekday + "'][data-period='" + cell.period + "']"
        );
        if (!td) return;
        var blockClass = 'cf-course-block ';
        if (cell.course_type === 'required') blockClass += 'cf-block-required';
        else blockClass += 'cf-block-elective';

        var metaParts = [];
        if (showTeacher && cell.teacher) metaParts.push(cell.teacher);
        if (showLocation && cell.location) metaParts.push(cell.location);
        var meta = metaParts.join('　');
        td.innerHTML = "<div class='" + blockClass + "'>" +
            "<span class='cname'>" + cfEscape(cell.course_name) + '</span>' +
            (meta ? "<span class='cmeta'>" + cfEscape(meta) + '</span>' : '') +
            '</div>';
    });
}

function renderWeekGrid(containerId, weeklyData, options) {
    options = options || {};
    var container = document.getElementById(containerId);
    if (!container) return;

    var maxPeriod = options.maxPeriod || 8;
    var showLocation = options.showLocation !== false;
    var showTeacher = options.showTeacher !== false;
    var compact = !!options.compact;

    var html = '<table class="week-grid' + (compact ? ' compact' : '') + '"><thead><tr><th class="period-head">節次</th>';
    for (var d = 0; d < 5; d++) {
        html += '<th>' + WEEKDAY_NAMES[d] + '</th>';
    }
    html += '</tr></thead><tbody>';

    for (var p = 1; p <= maxPeriod; p++) {
        html += '<tr><td class="period-head">第' + p + '節</td>';
        for (var d = 1; d <= 5; d++) {
            var cell = weeklyData[d + '-' + p];
            if (cell) {
                var typeClass = cell.course_type === 'required' ? ' cell-required' : ' cell-elective';
                html += '<td class="week-cell' + typeClass + '">';
                html += '<div class="wc-name">' + escapeHtml(cell.course_name) + '</div>';
                if (showTeacher && cell.teacher) {
                    html += '<div class="wc-teacher">' + escapeHtml(cell.teacher) + '</div>';
                }
                if (showLocation && cell.location) {
                    html += '<div class="wc-location">' + escapeHtml(cell.location) + '</div>';
                }
                html += '</td>';
            } else {
                html += '<td class="week-cell empty"></td>';
            }
        }
        html += '</tr>';
    }
    html += '</tbody></table>';
    container.innerHTML = html;
}

function cfOption(value, label) {
    var opt = document.createElement('option');
    opt.value = value;
    opt.textContent = label;
    return opt;
}

function cfFillSelect(id, items, placeholder) {
    var select = document.getElementById(id);
    select.innerHTML = '';
    if (placeholder) select.appendChild(cfOption('', placeholder));
    items.forEach(function(item) {
        select.appendChild(cfOption(item.value, item.label));
    });
}

function cfSelectedSemester(semesters) {
    var year = document.getElementById('yearFilter').value;
    var term = document.getElementById('semesterFilter').value;
    return semesters.find(function(s) {
        return String(s.academic_year) === year && String(s.term) === term;
    }) || semesters.find(function(s) { return s.is_current; }) || semesters[0];
}

function cfFetchJSON(url, options) {
    options = options || {};
    options.headers = options.headers || {};
    options.headers['X-CSRFToken'] = getCsrfToken();
    if (options.body && typeof options.body === 'object' && !(options.body instanceof FormData)) {
        options.body = JSON.stringify(options.body);
        options.headers['Content-Type'] = 'application/json';
    }
    return fetch(url, options);
}

function cfInitNav() {
    var navAccount = document.getElementById('navAccount');
    if (!navAccount) return;
    var roleLabels = { student: '學生', teacher: '老師', admin: '管理員' };
    fetch('/me/')
        .then(function(r) { return r.json(); })
        .then(function(data) {
            navAccount.textContent = data.account;
            document.getElementById('navName').textContent = data.real_name || data.account;
            document.getElementById('navRole').textContent = roleLabels[data.role] || data.role;
            if (data.avatar) {
                document.getElementById('navAvatar').src = data.avatar;
            }
        })
        .catch(function() {
            document.getElementById('navName').textContent = '載入失敗';
        });

    var identityBtn = document.querySelector('.cf-identity');
    if (identityBtn) {
        // 用 onclick 直接覆蓋，保證不會有重複綁定的衝突
        identityBtn.onclick = function(e) {
            // 如果點到卡片裡面（包括按鈕、文字），直接放行，絕對不關閉！
            if (e.target.closest('.cf-identity-menu')) {
                return;
            }
            e.stopPropagation();
            identityBtn.classList.toggle('active');
        };

        document.onclick = function(e) {
            // 只有點在整個頭像與卡片「外面」時才關閉
            if (!identityBtn.contains(e.target)) {
                identityBtn.classList.remove('active');
            }
        };
    }
}



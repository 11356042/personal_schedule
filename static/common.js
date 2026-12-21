function getCsrfToken() {
    const name = 'csrftoken';
    const cookies = document.cookie.split(';');
    for (let c of cookies) {
        const [key, val] = c.trim().split('=');
        if (key === name) return decodeURIComponent(val);
    }
    return '';
}

function showToast(msg, duration) {
    duration = duration || 3000;
    let container = document.getElementById('toast-container');
    if (!container) {
        container = document.createElement('div');
        container.id = 'toast-container';
        document.body.appendChild(container);
    }
    const toast = document.createElement('div');
    toast.className = 'toast-item';
    toast.textContent = msg;
    container.appendChild(toast);
    setTimeout(function() { toast.remove(); }, duration);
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

function renderWeekGrid(containerId, weeklyData, options) {
    options = options || {};
    var container = document.getElementById(containerId);
    if (!container) return;

    var maxPeriod = options.maxPeriod || 14;
    var showLocation = options.showLocation !== false;
    var showTeacher = options.showTeacher !== false;
    var compact = !!options.compact;

    var html = '<table class="week-grid' + (compact ? ' compact' : '') + '"><thead><tr><th class="period-head">節次</th>';
    for (var d = 0; d < 7; d++) {
        html += '<th>' + WEEKDAY_NAMES[d] + '</th>';
    }
    html += '</tr></thead><tbody>';

    for (var p = 1; p <= maxPeriod; p++) {
        html += '<tr><td class="period-head">第' + p + '節</td>';
        for (var d = 1; d <= 7; d++) {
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

function escapeHtml(str) {
    var div = document.createElement('div');
    div.textContent = str == null ? '' : String(str);
    return div.innerHTML;
}
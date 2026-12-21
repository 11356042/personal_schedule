function cfToast(msg) {
    var t = document.getElementById('cfToast');
    if (!t) return;
    t.textContent = msg;
    t.classList.add('show');
    setTimeout(function() { t.classList.remove('show'); }, 2500);
}

var CF_WEEKDAYS = ["一", "二", "三", "四", "五"];

function cfBuildGridBody(periodCount) {
    var html = "";
    for (var p = 1; p <= periodCount; p++) {
        html += "<tr><th class='period-col num'>" + p + "</th>";
        for (var d = 1; d <= 5; d++) {
            html += "<td data-weekday='" + d + "' data-period='" + p + "'></td>";
        }
        html += "</tr>";
    }
    return html;
}

function cfRenderCells(cells) {
    document.querySelectorAll(".cf-tt-table tbody td[data-weekday]").forEach(function(td) {
        td.innerHTML = "";
        td.classList.remove('cf-slot-preview', 'cf-slot-conflict');
    });
    cells.forEach(function(cell) {
        var td = document.querySelector(
            ".cf-tt-table tbody td[data-weekday='" + cell.weekday + "'][data-period='" + cell.period + "']"
        );
        if (!td) return;
        var blockClass = "cf-course-block ";
        if (cell.course_type === "required") blockClass += "cf-block-required";
        else if (cell.course_type === "office") blockClass += "cf-block-office";
        else blockClass += "cf-block-elective";

        var meta = [cell.teacher, cell.location].filter(Boolean).join("　");
        td.innerHTML = "<div class='" + blockClass + "'>" +
            "<span class='cname'>" + cfEscape(cell.course_name) + "</span>" +
            (meta ? "<span class='cmeta'>" + cfEscape(meta) + "</span>" : "") +
            "</div>";
    });
}

function cfEscape(text) {
    var div = document.createElement('div');
    div.textContent = text == null ? '' : String(text);
    return div.innerHTML;
}

function cfFetchJSON(url, options) {
    options = options || {};
    options.headers = options.headers || {};
    var m = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/);
    options.headers['X-CSRFToken'] = m ? decodeURIComponent(m[1]) : '';
    if (options.body && typeof options.body === 'object' && !(options.body instanceof FormData)) {
        options.body = JSON.stringify(options.body);
        options.headers['Content-Type'] = 'application/json';
    }
    return fetch(url, options);
}
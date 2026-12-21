var listMode = 'all';

function setListMode(mode) {
    listMode = mode;
    document.getElementById('btnAll').classList.toggle('btn-active', mode === 'all');
    document.getElementById('btnEnrolled').classList.toggle('btn-active', mode === 'enrolled');
    loadCourses();
}

function refreshCredits() {
    document.getElementById('miniWeekGrid') && renderWeekGrid('miniWeekGrid', window.HALL_WEEKLY || {}, {compact: true});
}

function loadCourses() {
    var q = document.getElementById('searchInput').value;
    var type = document.getElementById('typeFilter').value;
    var group = document.getElementById('groupFilter').value;
    fetch('/api/student/courses/?q=' + encodeURIComponent(q) + '&course_type=' + encodeURIComponent(type) + '&status=' + listMode)
    .then(function(r) { return r.json(); })
    .then(function(data) {
        if (data['錯誤訊息']) { showAlertModal(data['錯誤訊息']); return; }
        document.getElementById('courseCount').textContent = data.message;

        var groupSel = document.getElementById('groupFilter');
        var current = groupSel.value;
        var groups = {};
        data.courses.forEach(function(c) { if (c.group_name) groups[c.group_name] = true; });
        if (groupSel.options.length <= 1) {
            Object.keys(groups).sort().forEach(function(g) {
                var opt = document.createElement('option');
                opt.value = g; opt.textContent = g;
                groupSel.appendChild(opt);
            });
            groupSel.value = current;
        }

        document.getElementById('totalCredits').textContent = data.total_credits;
        document.getElementById('remainCredits').textContent = (data.credit_max - data.total_credits).toFixed(1);

        var tbody = document.getElementById('courseTable');
        tbody.innerHTML = '';
        data.courses.forEach(function(c) {
            var schedStr = c.schedules.map(function(s) {
                return '星期' + s.weekday + '第' + s.period + '節' + (c.location ? '（' + c.location + '）' : '');
            }).join('、');
            var btn;
            if (c.enrolled) {
                btn = '<button class="btn-drop" onclick="dropCourse(' + c.id + ')">退選</button>';
            } else if (c.full) {
                btn = '<button class="btn-enroll" disabled title="人數已達上限">已額滿</button>';
            } else {
                btn = '<button class="btn-enroll" onclick="enrollCourse(' + c.id + ')">加選</button>';
            }
            var noteHtml = c.note ? '<span class="note-tag note-' + (c.full ? 'full' : 'pending') + '">' + c.note + '</span>' : '';
            var tr = document.createElement('tr');
            tr.innerHTML = '<td>' + btn + '</td>' +
                '<td>' + escapeHtml(c.course_type) + '</td>' +
                '<td>' + escapeHtml(c.group_name || '-') + '</td>' +
                '<td><a href="javascript:void(0)" class="course-link" onclick="showSyllabus(' + c.id + ', \'' + escapeHtml(c.name).replace(/'/g, "\\'") + '\')">' + escapeHtml(c.name) + '</a></td>' +
                '<td>' + c.credits + '</td>' +
                '<td>' + escapeHtml(schedStr) + '</td>' +
                '<td>' + escapeHtml(c.teacher_name) + '</td>' +
                '<td>' + c.enrolled_count + '／' + c.capacity + '</td>' +
                '<td>' + noteHtml + '</td>';
            tbody.appendChild(tr);
        });
        if (!data.courses.length) {
            tbody.innerHTML = '<tr><td colspan="9" class="empty-state">查無課程</td></tr>';
        }
    });
}

function showSyllabus(courseId, name) {
    fetch('/api/student/course/' + courseId + '/syllabus/')
    .then(function(r) { return r.json(); })
    .then(function(data) {
        if (data['錯誤訊息']) { showAlertModal(data['錯誤訊息']); return; }
        document.getElementById('syllabusTitle').textContent = '課程大綱：' + data.name;
        document.getElementById('syllabusMeta').textContent =
            '授課老師：' + (data.teacher_name || '-') + '　學分：' + data.credits +
            (data.location ? '　地點：' + data.location : '');
        document.getElementById('syllabusBody').textContent = data.syllabus || '老師尚未填寫課程大綱。';
        document.getElementById('syllabusModal').classList.add('show');
    });
}

function closeSyllabus() {
    document.getElementById('syllabusModal').classList.remove('show');
}

function enrollCourse(courseId) {
    fetch('/api/student/enroll/', {
        method: 'POST',
        headers: {'Content-Type': 'application/json', 'X-CSRFToken': getCsrfToken()},
        body: JSON.stringify({course_id: courseId})
    }).then(function(r) { return r.json(); }).then(function(data) {
        if (data['錯誤訊息']) { showAlertModal(data['錯誤訊息']); }
        else { showToast(data.message); loadCourses(); }
    });
}

function dropCourse(courseId) {
    fetch('/api/student/drop/', {
        method: 'POST',
        headers: {'Content-Type': 'application/json', 'X-CSRFToken': getCsrfToken()},
        body: JSON.stringify({course_id: courseId})
    }).then(function(r) { return r.json(); }).then(function(data) {
        if (data['錯誤訊息']) { showAlertModal(data['錯誤訊息']); }
        else { showToast(data.message); loadCourses(); }
    });
}

document.getElementById('typeFilter').addEventListener('change', loadCourses);
document.getElementById('groupFilter').addEventListener('change', loadCourses);
document.getElementById('searchInput').addEventListener('keyup', function(e) {
    if (e.key === 'Enter') loadCourses();
});

setListMode('all');
refreshCredits();
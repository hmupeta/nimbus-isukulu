-- Run as school_app. Each school must see ONLY its own students.
\echo '--- no school set (must be 0) ---'
SELECT count(*) AS students_visible FROM students_student;

\echo '--- school-a sees only its own ---'
SELECT set_config('app.tenant_id', (SELECT id::text FROM tenancy_tenant WHERE slug='school-a'), false);
SELECT admission_no, first_name, last_name FROM students_student ORDER BY admission_no;

\echo '--- school-b sees only its own ---'
SELECT set_config('app.tenant_id', (SELECT id::text FROM tenancy_tenant WHERE slug='school-b'), false);
SELECT admission_no, first_name, last_name FROM students_student ORDER BY admission_no;

\echo '--- school-b inserts its OWN row (must succeed), then removes it ---'
INSERT INTO students_student (id, tenant_id, admission_no, first_name, last_name, gender, status, created_at)
SELECT gen_random_uuid(), id, 'TEST-1', 'Test', 'Row', '', 'ACTIVE', now() FROM tenancy_tenant WHERE slug='school-b';
DELETE FROM students_student WHERE admission_no = 'TEST-1';

\echo '--- school-b tries to insert a row for school-a (must FAIL) ---'
INSERT INTO students_student (id, tenant_id, admission_no, first_name, last_name, gender, status, created_at)
SELECT gen_random_uuid(), id, 'HACK-1', 'Evil', 'Row', '', 'ACTIVE', now() FROM tenancy_tenant WHERE slug='school-a';

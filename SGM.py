# app.py
import streamlit as st
import pandas as pd
import sqlite3
import hashlib
from datetime import datetime

# ============================================
# DATABASE SETUP
# ============================================

def init_database():
    """Initialize SQLite database and create tables"""
    conn = sqlite3.connect('students.db')
    c = conn.cursor()

    # Create students table - WITHOUT last_updated column initially
    c.execute('''CREATE TABLE IF NOT EXISTS students
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  student_number TEXT UNIQUE NOT NULL,
                  name TEXT NOT NULL,
                  degree1 REAL DEFAULT 0,
                  degree2 REAL DEFAULT 0)''')

    # Check if last_updated column exists, if not add it
    c.execute("PRAGMA table_info(students)")
    columns = [column[1] for column in c.fetchall()]
    if 'last_updated' not in columns:
        c.execute("ALTER TABLE students ADD COLUMN last_updated TEXT DEFAULT 'Not updated'")

    # Create admin table
    c.execute('''CREATE TABLE IF NOT EXISTS admin
                 (id INTEGER PRIMARY KEY,
                  password TEXT)''')

    # Insert default admin password if not exists
    c.execute("SELECT * FROM admin")
    if not c.fetchone():
        default_password = hashlib.sha256("admin123".encode()).hexdigest()
        c.execute("INSERT INTO admin (id, password) VALUES (1, ?)", (default_password,))

    conn.commit()
    conn.close()

def get_db_connection():
    """Get database connection"""
    return sqlite3.connect('students.db')

# ============================================
# STUDENT FUNCTIONS
# ============================================

def get_student_by_number(student_number):
    """Get student information by student number"""
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM students WHERE student_number = ?", (student_number,))
    student = c.fetchone()
    conn.close()

    if student:
        return {
            'id': student[0],
            'student_number': student[1],
            'name': student[2],
            'degree1': student[3],
            'degree2': student[4],
            'last_updated': student[5] if len(student) > 5 else 'Not updated'
        }
    return None

def update_student_degrees(student_number, degree1, degree2):
    """Student updates their own degrees"""
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("""UPDATE students
                  SET degree1 = ?, degree2 = ?, last_updated = ?
                  WHERE student_number = ?""",
              (degree1, degree2, datetime.now().strftime("%Y-%m-%d %H:%M"), student_number))
    conn.commit()
    conn.close()

# ============================================
# ADMIN FUNCTIONS
# ============================================

def verify_admin_password(password):
    """Verify admin password"""
    hashed = hashlib.sha256(password.encode()).hexdigest()
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT password FROM admin WHERE id = 1")
    result = c.fetchone()
    conn.close()
    return result and hashed == result[0]

def get_all_students():
    """Admin: Get all students with calculated average"""
    conn = get_db_connection()
    df = pd.read_sql_query("SELECT * FROM students", conn)
    conn.close()

    if not df.empty:
        df['average'] = (df['degree1'] + df['degree2']) / 2
        df['average'] = df['average'].round(2)
        df['status'] = df['average'].apply(lambda x: '✅ Pass' if x >= 50 else '❌ Fail')

        # Ensure last_updated column exists
        if 'last_updated' not in df.columns:
            df['last_updated'] = 'Not updated'
    return df

def add_student_admin(student_number, name):
    """Admin: Add new student"""
    conn = get_db_connection()
    c = conn.cursor()
    try:
        c.execute("INSERT INTO students (student_number, name, degree1, degree2, last_updated) VALUES (?, ?, 0, 0, 'Not updated')",
                  (student_number, name))
        conn.commit()
        success = True
    except sqlite3.IntegrityError:
        success = False
    conn.close()
    return success

def update_student_admin(student_id, student_number, name):
    """Admin: Update student info"""
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("UPDATE students SET student_number = ?, name = ? WHERE id = ?",
              (student_number, name, student_id))
    conn.commit()
    conn.close()

def delete_student_admin(student_id):
    """Admin: Delete student"""
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("DELETE FROM students WHERE id = ?", (student_id,))
    conn.commit()
    conn.close()

def reset_student_degrees(student_id):
    """Admin: Reset student degrees to zero"""
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("UPDATE students SET degree1 = 0, degree2 = 0, last_updated = 'Reset by admin' WHERE id = ?",
              (student_id,))
    conn.commit()
    conn.close()

# ============================================
# MAIN APP
# ============================================

def main():
    st.set_page_config(
        page_title="Student Portal",
        page_icon="🎓",
        layout="wide"
    )

    # Initialize database
    init_database()

    # Custom CSS
    st.markdown("""
        <style>
        .main-header {
            text-align: center;
            padding: 2rem;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            border-radius: 10px;
            margin-bottom: 2rem;
        }
        .student-card {
            background: white;
            padding: 2rem;
            border-radius: 10px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
            margin-bottom: 1rem;
        }
        </style>
    """, unsafe_allow_html=True)

    st.markdown('<div class="main-header"><h1>🎓 Student Academic Portal</h1></div>', unsafe_allow_html=True)

    # Create tabs for Student and Admin
    tab1, tab2 = st.tabs(["👨‍🎓 Student Portal", "🔐 Admin Panel"])

    # ========================================
    # STUDENT PORTAL
    # ========================================
    with tab1:
        st.markdown("### Enter Your Student Number")

        student_number = st.text_input("Student Number:", placeholder="e.g., STU001", key="student_login")

        if student_number:
            student = get_student_by_number(student_number)

            if student:
                st.markdown(f"<div class='student-card'>", unsafe_allow_html=True)
                st.markdown(f"## Welcome, **{student['name']}**!")

                col1, col2, col3 = st.columns(3)
                with col1:
                    st.metric("Current Degree 1", f"{student['degree1']}")
                with col2:
                    st.metric("Current Degree 2", f"{student['degree2']}")
                with col3:
                    avg = (student['degree1'] + student['degree2']) / 2
                    st.metric("Your Average", f"{avg:.2f}")

                st.markdown("---")
                st.markdown("### Update Your Degrees")

                with st.form("student_update_form"):
                    new_deg1 = st.number_input("Degree 1", value=float(student['degree1']), min_value=0.0, max_value=100.0, step=0.5)
                    new_deg2 = st.number_input("Degree 2", value=float(student['degree2']), min_value=0.0, max_value=100.0, step=0.5)

                    if st.form_submit_button("Update My Degrees", use_container_width=True):
                        update_student_degrees(student_number, new_deg1, new_deg2)
                        st.success("✅ Your degrees have been updated successfully!")
                        st.balloons()
                        st.rerun()

                st.markdown(f"*Last updated: {student['last_updated']}*")
                st.markdown("</div>", unsafe_allow_html=True)

            else:
                st.error(f"❌ No student found with number: {student_number}")
                st.info("Please check your student number or contact admin.")

    # ========================================
    # ADMIN PANEL
    # ========================================
    with tab2:
        st.markdown("### Admin Login")

        # Check if admin is logged in
        if 'admin_logged_in' not in st.session_state:
            st.session_state['admin_logged_in'] = False

        if not st.session_state['admin_logged_in']:
            admin_password = st.text_input("Password", type="password", key="admin_pass")

            if st.button("Login"):
                if verify_admin_password(admin_password):
                    st.session_state['admin_logged_in'] = True
                    st.success("✅ Admin login successful!")
                    st.rerun()
                else:
                    st.error("❌ Invalid password")

        else:
            st.success("✅ Logged in as Admin")

            if st.button("Logout"):
                st.session_state['admin_logged_in'] = False
                st.rerun()

            st.markdown("---")

            # Admin tabs
            admin_tab1, admin_tab2, admin_tab3 = st.tabs(["📋 View All Students", "➕ Add Student", "✏️ Manage Students"])

            # Tab 1: View All Students
            with admin_tab1:
                st.markdown("### All Students Record")

                df = get_all_students()

                if df.empty:
                    st.info("No students in database yet. Add your first student!")
                else:
                    # Display the dataframe
                    st.dataframe(
                        df[['student_number', 'name', 'degree1', 'degree2', 'average', 'status', 'last_updated']],
                        use_container_width=True,
                        hide_index=True
                    )

                    # Statistics
                    st.markdown("### 📊 Summary Statistics")
                    col_s1, col_s2, col_s3, col_s4 = st.columns(4)

                    with col_s1:
                        st.metric("Total Students", len(df))
                    with col_s2:
                        st.metric("Class Average", f"{df['average'].mean():.2f}")
                    with col_s3:
                        pass_count = len(df[df['average'] >= 50])
                        st.metric("Passing Students", pass_count)
                    with col_s4:
                        fail_count = len(df[df['average'] < 50])
                        st.metric("Failing Students", fail_count)

                    # Download option
                    csv = df.to_csv(index=False)
                    st.download_button(
                        label="📥 Download as CSV",
                        data=csv,
                        file_name="students_record.csv",
                        mime="text/csv"
                    )

            # Tab 2: Add New Student
            with admin_tab2:
                st.markdown("### Add New Student")

                with st.form("add_student_form"):
                    new_number = st.text_input("Student Number *", placeholder="e.g., STU001")
                    new_name = st.text_input("Full Name *", placeholder="John Doe")

                    if st.form_submit_button("➕ Add Student"):
                        if new_number and new_name:
                            if add_student_admin(new_number, new_name):
                                st.success(f"✅ Student {new_name} added successfully!")
                                st.balloons()
                            else:
                                st.error("❌ Student number already exists!")
                        else:
                            st.error("❌ Student number and name are required!")

            # Tab 3: Manage Students
            with admin_tab3:
                st.markdown("### Manage Existing Students")

                df = get_all_students()

                if not df.empty:
                    # Student selector
                    student_options = df.apply(lambda x: f"{x['student_number']} - {x['name']}", axis=1).tolist()
                    selected = st.selectbox("Select Student", student_options)

                    if selected:
                        student_id = df[df.apply(lambda x: f"{x['student_number']} - {x['name']}", axis=1) == selected]['id'].iloc[0]
                        student_data = df[df['id'] == student_id].iloc[0]

                        col_m1, col_m2, col_m3 = st.columns(3)

                        with col_m1:
                            st.markdown("#### Current Info")
                            st.write(f"**Number:** {student_data['student_number']}")
                            st.write(f"**Name:** {student_data['name']}")
                            st.write(f"**Degree 1:** {student_data['degree1']}")
                            st.write(f"**Degree 2:** {student_data['degree2']}")
                            st.write(f"**Average:** {student_data['average']}")

                        with col_m2:
                            st.markdown("#### ✏️ Edit Student")
                            with st.form("edit_student_form"):
                                new_num = st.text_input("Student Number", value=student_data['student_number'])
                                new_name = st.text_input("Name", value=student_data['name'])

                                if st.form_submit_button("Update Info"):
                                    update_student_admin(student_id, new_num, new_name)
                                    st.success("✅ Student info updated!")
                                    st.rerun()

                        with col_m3:
                            st.markdown("#### 🗑️ Actions")
                            if st.button("🔄 Reset Degrees to Zero", use_container_width=True):
                                reset_student_degrees(student_id)
                                st.success("✅ Degrees reset!")
                                st.rerun()

                            if st.button("❌ Delete Student", use_container_width=True, type="primary"):
                                delete_student_admin(student_id)
                                st.success("✅ Student deleted!")
                                st.rerun()
                else:
                    st.info("No students to manage yet.")

# ============================================
# RUN THE APP
# ============================================

if __name__ == "__main__":
    main()
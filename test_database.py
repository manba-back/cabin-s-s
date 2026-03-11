
import os
import time
import json
from database.db_manager import DatabaseManager

def test_database():
    print("Testing DatabaseManager...")
    db_file = "test_cabin_biosignal.db"
    
    # Clean up previous test file
    if os.path.exists(db_file):
        os.remove(db_file)
        
    db = DatabaseManager(db_file)
    
    # 1. Test Subject Management
    print("\n1. Testing Subject Management")
    subject_id = "TEST_SUB_001"
    success = db.add_subject(subject_id, "Test Subject", 25, "M", "Test notes")
    print(f"Add subject: {'Success' if success else 'Failed'}")
    
    subject = db.get_subject(subject_id)
    if subject:
        print(f"Get subject: Found {subject.name} ({subject.id})")
    else:
        print("Get subject: Not found")
        
    # 2. Test Experiment Creation
    print("\n2. Testing Experiment Creation")
    exp_id = db.create_experiment(subject_id, "test_protocol", 250, 8)
    print(f"Created experiment ID: {exp_id}")
    
    db.start_experiment(exp_id)
    print("Experiment started")
    
    # 3. Test Data Storage
    print("\n3. Testing Data Storage")
    # Save some dummy data
    for i in range(10):
        timestamp = time.time() + i * 0.004
        data = [float(j + i) for j in range(8)]
        db.save_biosignal_data(exp_id, timestamp, data)
        
    print("Saved 10 samples of biosignal data")
    
    # Save markers
    db.save_event_marker(exp_id, time.time(), "marker", "Test Marker")
    print("Saved event marker")
    
    # 4. Test Data Retrieval
    print("\n4. Testing Data Retrieval")
    data = db.get_biosignal_data(exp_id)
    print(f"Retrieved {len(data)} samples")
    if data:
        print(f"First sample: {data[0]}")
        
    markers = db.get_event_markers(exp_id)
    print(f"Retrieved {len(markers)} markers")
    if markers:
        print(f"First marker: {markers[0]}")
        
    # 5. Test Export
    print("\n5. Testing Data Export")
    export_file = "test_export.csv"
    db.export_experiment_data(exp_id, export_file, format="csv")
    if os.path.exists(export_file):
        print(f"Export successful: {export_file}")
        os.remove(export_file)
    else:
        print("Export failed")
        
    db.end_experiment(exp_id)
    print("Experiment ended")
    
    db.close()
    
    # Clean up
    if os.path.exists(db_file):
        os.remove(db_file)
    print("\nDatabase test completed")

if __name__ == "__main__":
    test_database()

from flask import Flask, request, jsonify
from flask_cors import CORS
import logging
from utils import flatten_file, upload_file_to_s3, start_lending_analysis, get_lending_analysis, transform_data

# intializing app
app = Flask(__name__)
CORS(app)

# intializing logging
logging.basicConfig(
    filename="logs/app.log",        
    level=logging.INFO,             
    format="%(asctime)s - %(levelname)s - %(message)s", 
)

# helper
def error_response(message, code=400):
    return jsonify({"message": message}), code

# api's
@app.route("/upload", methods=["POST"])
def upload_file():
    try:
        if "file" not in request.files:
            return jsonify({"message": "No file part"}), 400
        
        file = request.files['file']

        if file.filename == "":
            logging.error("No file present in the request body.")
            return error_response("No selected file")
        
        if file and file.filename.lower().endswith(".pdf"):
            flattened_file = flatten_file(file)
            if flattened_file is None:
                logging.error("Failed to flatten file.")
                return error_response("Couldn't process your PDF. Please try again.")
            
            filename = upload_file_to_s3(file, flattened_file)
            if filename is None:
                logging.error("Failed to upload file to s3.")
                return error_response("Upload failed. Please try again.")
            
            job_id = start_lending_analysis(filename)
            if job_id is None:
                logging.error("Failed to start document analysis.")
                return error_response("Failed to start document analysis. Please try again.")
            
            lending_analysis_result  = get_lending_analysis(job_id)
            if lending_analysis_result  is None:
                logging.error("Failed to get document analysis status.")
                return error_response("Failed to get document analysis status. Please try again.")
            
            data = transform_data(lending_analysis_result)
            if data is None:
                return error_response("Failed to transform data. Please try again.")

            return jsonify(data), 200
        else:
            return error_response("Invalid file type. Only pdf allowed.")
    except Exception as e:
        return error_response("Unexpected error occurred while uploading and analysing. Please try again.")
    

if __name__ == "__main__":
    app.run(debug=True)
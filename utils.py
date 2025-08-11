import io
import os
import time
import boto3
import tempfile
from fillpdf import fillpdfs
from datetime import datetime
from werkzeug.utils import secure_filename


# intializing s3
s3 = boto3.client('s3')
bucket = os.getenv("S3_BUCKET")

# intializing textract
textract = boto3.client('textract')

def flatten_file(file):
    try:
        # save the file in temp directory
        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as temp_input:
            file.save(temp_input.name)
            temp_input_path = temp_input.name

        # create a temp output directory
        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as temp_output:
            temp_output_path = temp_output.name

        #flatten the file
        fillpdfs.flatten_pdf(temp_input_path, temp_output_path)

        # read it as stream of data
        with open(temp_output_path, 'rb') as f:
            flattened_stream = io.BytesIO(f.read())

        # cleaning up the temp directory created
        os.remove(temp_input.name)
        os.remove(temp_output.name)

        # reset stream pointer
        flattened_stream.seek(0)

        return flattened_stream
    except Exception as e:
        print(f"[ERROR] Failed to flatten file: {str(e)}")
        return None

def upload_file_to_s3(file, file_stream):
    try:
        #add timestamp to filename to make it unique
        filename, ext = os.path.splitext(file.filename)
        secured_filename = secure_filename(filename)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        unique_filename = f"{secured_filename}_{timestamp}{ext}"

        # upload it s3
        s3.upload_fileobj(
            Fileobj = file_stream,
            Bucket = bucket,
            Key = unique_filename,
            ExtraArgs={'ContentType': 'application/pdf'}
        )
        return unique_filename
    except Exception as e:
        print(f"[ERROR] Failed to upload file to s3: {str(e)}")
        return None

def start_lending_analysis(filename):
    try:
        response = textract.start_lending_analysis(
                    DocumentLocation={
                        'S3Object': {
                            'Bucket': bucket,
                            'Name': filename,
                            }
                        }
                    )
        job_id = response['JobId']
        return job_id
    except Exception as e:
        print(f"[ERROR] Failed to start lending analysis service: {str(e)}")
        return None
    
def get_lending_analysis(job_id):
    try:
        while True:
            print("Getting Status....")
            result = textract.get_lending_analysis(JobId=job_id)
            status = result['JobStatus']
            if status == 'SUCCEEDED':
                break
            elif status == 'FAILED':
                raise Exception("Textract failed!")
            time.sleep(2)
        return result
    except Exception as e:
        print(f"[ERROR] Failed to get lending analsyis service status: {str(e)}")
        return None
    
def transform_data(result):
    try:
        data ={}
        for page in result['Results']:
            for e in page.get('Extractions')[0]['LendingDocument']['LendingFields']:
                typ = e.get("Type")
                if typ == "BORROWER_NAME":
                    try:
                        value = e.get("ValueDetections")[0]['Text']
                    except Exception as e:
                        value = None
                    data['borrower_name'] = value
                elif typ == "SSN":
                    try:
                        value = e.get("ValueDetections")[0]['Text']
                    except Exception as e:
                        value = None
                    data['social_security_number'] = value
                elif typ == "BIRTH_DATE":
                    try:
                        value = e.get("ValueDetections")[0]['Text']
                    except Exception as e:
                        value = None
                    data['date_of_birth'] = value
            break
        return data
    except Exception as e:
        print(f"[ERROR] Failed to transform data: {str(e)}")
        return None
    
import os
import json
import shutil
import subprocess
import requests
import pandas as pd

class ETLTools:

    def __init__(self):
        pass

    @staticmethod
    def _fetch_json(url: str):
        """GET json. Falls back to curl if Python's TLS is reset (browser works but requests doesn't)."""
        try:
            response = requests.get(
                url,
                timeout=30,
                headers={"User-Agent": "Mozilla/5.0 (data-agent)", "Accept": "application/json"},
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.ConnectionError as req_err:
            curl = shutil.which("curl.exe") or shutil.which("curl")
            if not curl:
                raise RuntimeError(f"requests failed ({req_err}); curl not found on PATH")
            out = subprocess.run(
                [curl, "-s", "-S", "-L", "--fail", "--max-time", "30", url],
                capture_output=True, text=True, timeout=40,
            )
            if out.returncode != 0:
                raise RuntimeError(
                    f"requests failed ({req_err}); curl also failed "
                    f"(code {out.returncode}): {out.stderr.strip()}"
                )
            return json.loads(out.stdout)

    def extract_load(self,url:str, output_folder:str, format:str):
        """
        This tool extracts the data from the API (url) and loads it into the
        the desired location (output_folder).

        Args:
            url (str): The API endpoint from which to extract data.
            output_folder (str): The folder where the extracted data will be saved.
        
        Returns:
            str: A message indicating the success or failure of the operation.

        """

        project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
        output_folder = os.path.join(project_root, output_folder)      

        try:
            data = self._fetch_json(url)

            filename = os.path.join(output_folder, f"extracted_data.{format}")
            os.makedirs(output_folder, exist_ok=True)

            if isinstance(data, dict) and isinstance(data.get("results"), list):
                records = data["results"]          # paginated APIs (e.g. PokeAPI)
            elif isinstance(data, list):
                records = data                     # plain list APIs
            else:
                records = [data]                   # single object
            df = pd.json_normalize(records)
            if format == "csv":
                df.to_csv(filename, index=False)
            elif format == "json":
                df.to_json(filename, orient="records", lines=True)
            elif format == "parquet":
                df.to_parquet(filename, index=False)
            else:
                return f"Unsupported format: {format}"

            return f"Data successfully extracted and saved to {filename}"
        except requests.exceptions.RequestException as e:
            return f"Failed to extract data ({type(e).__name__}): {e}"
        except Exception as e:
            return f"Failed while processing data ({type(e).__name__}): {e}"


    def transform_load_context(self, file_path:str):
        """
        This tool transforms the data from the specified file and loads it into the
        desired location (output_folder).

        Args:
            file_path (str): The path to the file containing the data to be transformed.
            output_folder (str): The folder where the transformed data will be saved.
            output_format (str): The format in which to save the transformed data (csv, json, parquet).
        Returns:
            str: A message indicating the success or failure of the operation.
        """

        file_extension = os.path.splitext(file_path)[1].lower()
        if file_extension == ".csv":
            df = pd.read_csv(file_path)
        elif file_extension == ".json":
            df = pd.read_json(file_path, lines=True)
        elif file_extension == ".parquet":
            df = pd.read_parquet(file_path)
        else:
            return f"Unsupported file format: {file_extension}"

        top_3_rows = str(df.head(3))

        return top_3_rows


    def execute_code(self,code:str):
        """
        This tool executes the provided code and returns the output.

        Args:
            code (str): The code to be executed.
        Returns:
            str: The output of the executed code or an error message if execution fails.
        """

        try:
            exec(code)
            return "Code executed successfully."
        except Exception as e:
            return f"Failed to execute code: {e}"


if __name__ == "__main__":
    obj = ETLTools()
    path = "C:\\Data_Agent\\data\\extract\\extracted_data.csv"
    print(obj.transform_load_context(path))
          
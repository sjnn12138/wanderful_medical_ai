import pandas as pd
import sqlite3
import os
from sqlalchemy import create_engine
from MSchema.schema_engine import SchemaEngine
from pydantic import Field, BaseModel
from typing import Type

from app.tool.base import BaseTool

class ExcelToSQLiteToolInput(BaseModel):
    excel_path: str = Field(..., description="The full path to the input Excel file.")
    class_room: str = Field(..., description="The classroom identifier for the SQLite database.")
    save_path: str = Field(..., description="The directory path to save the SQLite database file.")

class ExcelToSQLiteTool(BaseTool):
    """
    A tool to convert an Excel file into a SQLite database.
    Each sheet in the Excel file will be converted into a table in the SQLite database.
    """
    name: str = "ExcelToSQLite"
    description: str = (
        "Converts an Excel file to a SQLite database file. "
        "Specify the path to the Excel file and optionally the path for the new SQLite file. "
        "Each sheet in the Excel file becomes a table in the database."
    )
    args_schema: Type[BaseModel] = ExcelToSQLiteToolInput

    async def execute(self, excel_path: str, class_room: str, save_path: str) -> str:
        """
        Executes the conversion from Excel to SQLite.
        """
        if not os.path.exists(excel_path):
            return f"Error: The file '{excel_path}' does not exist."
            
        # Create save_path if it doesn't exist
        os.makedirs(save_path, exist_ok=True)
        
        # Construct sqlite_path
        sqlite_path = os.path.join(save_path, f"{class_room}.sqlite")
        
        # Determine if_exists mode based on file existence
        if_exists_mode = 'append' if os.path.exists(sqlite_path) else 'replace'
        action = "updated" if os.path.exists(sqlite_path) else "created"

        try:
            # Read all sheets from the Excel file
            xls = pd.ExcelFile(excel_path)
            sheets = xls.sheet_names

            # Create a connection to the SQLite database
            conn = sqlite3.connect(sqlite_path)

            # Iterate over each sheet and write/append it to a table
            for sheet_name in sheets:
                df = pd.read_excel(xls, sheet_name=sheet_name)
                # Sanitize sheet name to be a valid SQL table name
                table_name = "".join(e for e in sheet_name if e.isalnum() or e == '_')
                if not table_name:
                    table_name = f"sheet_{sheets.index(sheet_name)}"

                df.to_sql(table_name, conn, if_exists=if_exists_mode, index=False)

            # Close the connection
            conn.close()
            
            # Generate M-Schema JSON file
            json_path = os.path.join(save_path, f"{class_room}.json")
            # Remove existing JSON file if present
            if os.path.exists(json_path):
                os.remove(json_path)
            
            # Create the engine for the SQLite database
            abs_db_path = os.path.abspath(sqlite_path)
            db_engine = create_engine(f'sqlite:///{abs_db_path}')
            schema_engine = SchemaEngine(engine=db_engine, db_name=class_room)
            mschema = schema_engine.mschema
            mschema.save(json_path)

            return f"Successfully {action} database '{sqlite_path}' from '{excel_path}' and generated M-Schema JSON at '{json_path}'. Tables {'appended to' if if_exists_mode == 'append' else 'created in'}: {', '.join(sheets)}"

        except Exception as e:
            return f"An error occurred: {e}. Please ensure you have pandas, openpyxl, sqlalchemy, and MSchema installed (`pip install pandas openpyxl sqlalchemy MSchema`)."

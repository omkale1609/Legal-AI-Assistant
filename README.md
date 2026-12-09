# Legal AI Assistant

## Project Description

The Legal AI Assistant is an AI-powered web application developed using Python, FastAPI, HTML, CSS, and JavaScript.

The main purpose of this project is to help users understand legal information, ask law-related questions, and receive AI-generated responses.

The project explores Large Language Models (LLMs) and Retrieval-Augmented Generation (RAG) to provide relevant and informative legal assistance.

## Technologies Used

1. Python
2. FastAPI
3. HTML
4. CSS
5. JavaScript
6. Large Language Models (LLMs)
7. Retrieval-Augmented Generation (RAG)

## Features

- AI-powered legal question answering.
- Provides information related to legal topics.
- Simple and user-friendly interface.
- FastAPI-based backend.
- Integration with Large Language Models.
- Retrieval-Augmented Generation for retrieving relevant legal information.

## Project Structure

Legal-AI-Assistant/
    app/
        config.py
        main.py
        static/
            css/
                style.css
            js/
                script.js
        templates/
            base.html
            index.html
    .env.example
    .gitignore
    requirements.txt
    README.md

## Installation and Setup

Step 1: Clone the repository.

git clone https://github.com/omkale1609/Legal-AI-Assistant.git

Step 2: Navigate to the project directory.

cd Legal-AI-Assistant

Step 3: Create a virtual environment.

python -m venv legal_ai

Step 4: Activate the virtual environment.

legal_ai\Scripts\activate

Step 5: Install the required dependencies.

pip install -r requirements.txt

Step 6: Configure the environment variables using the .env.example file.

Step 7: Run the application.

uvicorn app.main:app --reload

Step 8: Open the application in your browser.

http://127.0.0.1:8000

## Project Objective

The objective of this project is to develop an intelligent legal assistance system that uses modern AI technologies to make legal information easier to access and understand.

## Future Enhancements

- Integration with legal document databases.
- Improved RAG-based question answering.
- Support for multiple legal document formats.
- Better accuracy and contextual responses.
- Deployment as a web application.

## Author
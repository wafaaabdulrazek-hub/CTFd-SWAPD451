pipeline {
    agent any
    stages {
        stage('Checkout') {
            steps {
                checkout scm
            }
        }
        stage('Install dependencies') {
            steps {
                sh '''
                    python3 -m venv .tools
                    . .tools/bin/activate
                    pip install --upgrade pip uv
                    uv sync --python 3.11
                '''
            }
        }
    }
}

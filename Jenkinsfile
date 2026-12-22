pipeline {
    agent any
    // NEW 1: the RELEASE tick box (unticked by default)
    parameters {
        booleanParam(name: 'RELEASE', defaultValue: false, description: 'Tick to create the v2.0 tag and GitHub Release')
    }
    triggers {
        // Check GitHub for new commits every 5 minutes and build if something changed
        pollSCM('H/5 * * * *')
        // Nightly build at around 2 AM
        cron('H 2 * * *')
    }
    stages {
        stage('Checkout') {
            steps {
                slackSend(color: '#439FE0', message: "Build STARTED: ${env.JOB_NAME} #${env.BUILD_NUMBER} (${env.BUILD_URL})")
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
                    uv pip install --python .venv/bin/python pylint flake8 bandit
                '''
            }
        }
        stage('Lint & Static Analysis') {
            steps {
                sh '''
                    .venv/bin/flake8 CTFd --max-line-length=120 --exit-zero --output-file=flake8-report.txt
                    .venv/bin/pylint CTFd --exit-zero --output-format=parseable > pylint-report.txt
                    .venv/bin/bandit -r CTFd -f json -o bandit-report.json --exit-zero
                '''
            }
            post {
                always {
                    archiveArtifacts artifacts: 'flake8-report.txt, pylint-report.txt, bandit-report.json', allowEmptyArchive: true
                }
            }
        }
        stage('Unit Tests') {
            steps {
                catchError(buildResult: 'UNSTABLE', stageResult: 'UNSTABLE') {
                    sh '''
                        .venv/bin/pytest -n auto -p no:randomly \
                            --cov=CTFd --cov-report=xml:coverage.xml \
                            --junitxml=test-results.xml \
                            -W ignore::sqlalchemy.exc.SADeprecationWarning \
                            -W ignore::sqlalchemy.exc.SAWarning
                    '''
                }
            }
            post {
                always {
                    junit allowEmptyResults: true, testResults: 'test-results.xml'
                    archiveArtifacts artifacts: 'coverage.xml', allowEmptyArchive: true
                    recordCoverage(
                        tools: [[parser: 'COBERTURA', pattern: 'coverage.xml']],
                        id: 'coverage', name: 'Code Coverage',
                        sourceCodeRetention: 'EVERY_BUILD',
                        qualityGates: [[threshold: 80.0, metric: 'LINE',
                                        baseline: 'PROJECT', criticality: 'FAILURE']]
                    )
                }
            }
        }
        stage('SonarQube Analysis') {
            steps {
                script {
                    def scannerHome = tool 'sonar-scanner'
                    withSonarQubeEnv('sonarqube') {
                        sh "${scannerHome}/bin/sonar-scanner"
                    }
                }
            }
        }
        stage('Quality Gate') {
            steps {
                timeout(time: 10, unit: 'MINUTES') {
                    script {
                        def qg = waitForQualityGate()
                        slackSend(color: qg.status == 'OK' ? 'good' : 'danger',
                                  message: "SonarQube quality gate for ${env.JOB_NAME} #${env.BUILD_NUMBER}: ${qg.status}")
                        if (qg.status != 'OK') {
                            error "Pipeline aborted due to quality gate failure: ${qg.status}"
                        }
                    }
                }
            }
        }
        stage('Build & Package') {
            steps {
                // NEW 2: delete old ZIPs first, then make this build's ZIP
                sh '''
                    rm -f ctfd-*.zip
                    git archive --format=zip -o ctfd-build-${BUILD_NUMBER}.zip HEAD
                '''
            }
            post {
                success {
                    archiveArtifacts artifacts: 'ctfd-build-*.zip'
                }
            }
        }
        // NEW 3: runs only when the RELEASE box is ticked
        stage('Release v2.0') {
            when { expression { params.RELEASE } }
            steps {
                withCredentials([string(credentialsId: 'github-token', variable: 'GH_TOKEN')]) {
                    sh '''
                        git archive --format=zip -o ctfd-v2.0.zip HEAD
                        git config user.name "Jenkins"
                        git config user.email "jenkins@localhost"
                        git tag -a v2.0 -m "CTFd v2.0 release" -f
                        git push -f https://x-access-token:${GH_TOKEN}@github.com/wafaaabdulrazek-hub/CTFd-SWAPD451.git v2.0
                        python3 scripts/create_release.py
                    '''
                }
            }
            post {
                success {
                    archiveArtifacts artifacts: 'ctfd-v2.0.zip'
                    slackSend(color: 'good', message: "Released CTFd v2.0: https://github.com/wafaaabdulrazek-hub/CTFd-SWAPD451/releases/tag/v2.0")
                }
            }
        }
    }
    post {
        success {
            slackSend(color: 'good', message: "Build SUCCESS: ${env.JOB_NAME} #${env.BUILD_NUMBER} (${env.BUILD_URL})")
        }
        unstable {
            slackSend(color: 'warning', message: "Build UNSTABLE (some tests failed): ${env.JOB_NAME} #${env.BUILD_NUMBER} (${env.BUILD_URL})")
        }
        failure {
            slackSend(color: 'danger', message: "Build FAILED: ${env.JOB_NAME} #${env.BUILD_NUMBER} (${env.BUILD_URL})")
        }
    }
}
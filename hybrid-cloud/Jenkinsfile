pipeline {
    agent any
    options {
        disableConcurrentBuilds()
        skipDefaultCheckout(true)
        timeout(time: 25, unit: 'MINUTES')
        buildDiscarder(logRotator(numToKeepStr: '30'))
    }
    parameters {
        string(name: 'PAYLOAD', defaultValue: '', description: 'Portal-generated deployment request; use the dashboard.')
    }
    stages {
        stage('Checkout') { steps { checkout scm } }
        stage('Validate') { steps { sh 'python3 ci/deploy.py validate' } }
        stage('Build') { steps { sh 'docker build --build-arg BUILD_VERSION="$BUILD_NUMBER" -t "hybrid-lab:build-$BUILD_NUMBER" sample' } }
        stage('Test') { steps { sh "python3 -m unittest discover -s sample -p 'test_*.py'" } }
        stage('Deploy and verify') { steps { sh 'python3 ci/deploy.py deploy' } }
    }
    post {
        always { sh 'docker image rm "hybrid-lab:build-$BUILD_NUMBER" >/dev/null 2>&1 || true' }
    }
}

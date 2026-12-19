// This file relates to internal XMOS infrastructure and should be ignored by external users
 
@Library('xmos_jenkins_shared_library@v0.43.0') _

getApproval()
pipeline {

    agent none

    parameters {
        string(
            name: 'TOOLS_VERSION',
            defaultValue: '15.3.1',
            description: 'XTC tools version'
        )
        string(
            name: 'XMOSDOC_VERSION',
            defaultValue: 'v7.4.0',
            description: 'xmosdoc version'
        )
        string(
            name: 'INFR_APPS_VERSION',
            defaultValue: 'v3.1.1',
            description: 'The infr_apps version'
        )
    }

    options {
        skipDefaultCheckout()
        timestamps()
        buildDiscarder(xmosDiscardBuildSettings(onlyArtifacts = false))
    }

    stages {
        stage('🏗️ Build & Test') {
            parallel {
                stage('🏗️ Build and sim tests') {
                    agent { label 'x86_64 && linux && documentation' }
                    stages {
                        stage('Checkout') {
                            steps {
                                println "Stage running on ${env.NODE_NAME}"
                                script {
                                    def (server, user, repo) = extractFromScmUrl()
                                    env.REPO_NAME = repo
                                }
                                dir(REPO_NAME) {
                                    checkoutScmShallow()
                                }
                            }
                        }

                        stage('Examples build') {
                            steps {
                                dir("${REPO_NAME}/examples") {
                                    xcoreBuild()
                                }
                            }
                        }

                        stage('Repo checks') {
                            steps {
                                warnError("Repo checks failed") {
                                    runRepoChecks("${WORKSPACE}/${REPO_NAME}")
                                }
                            }
                        }

                        stage('Doc build') {
                            steps {
                                dir(REPO_NAME) {
                                    buildDocs()
                                }
                            }
                        }

                        stage('Sim tests') {
                            steps {
                                dir("${REPO_NAME}/tests") {
                                    withTools(params.TOOLS_VERSION) {
                                        createVenv(reqFile: "requirements.txt")
                                        withVenv {
                                            xcoreBuild(archiveBins: false)
                                            sh "pytest -k _xsim -vv -n auto --junitxml=pytest_result.xml"
                                        }
                                    }
                                }
                            }
                            post {
                                always {
                                    junit "${REPO_NAME}/tests/**/pytest_*.xml"
                                }
                            }
                        }

                        stage("Archive sandbox") {
                            steps {
                                archiveSandbox(REPO_NAME)
                            }
                        }
                    }
                    post {
                        cleanup {
                            xcoreCleanSandbox()
                        }
                    }
                } // stage Build and test

                stage('🏗️ Build and hardware tests') {
                    agent { label 'xcore.ai' }
                    stages {
                        stage('Checkout') {
                            steps {
                                println "Stage running on ${env.NODE_NAME}"
                                script {
                                    def (server, user, repo) = extractFromScmUrl()
                                    env.REPO_NAME = repo
                                }
                                dir(REPO_NAME) {
                                    checkoutScmShallow()
                                    sh 'git submodule update --init --recursive --depth 1'
                                 }
                            }
                        }
                        stage('Build Analysis SW') {
                            agent {
                                dockerfile {
                                    filename "${REPO_NAME}/Dockerfile"
                                    reuseNode true
                                }
                            }
                            steps {
                                dir("${REPO_NAME}/submodules/SP800-90B_EntropyAssessment/cpp") {
                                    sh '''
                                        set -eu
                                        make iid
                                        dependencies=$(ldd ./ea_iid)
                                        # test_hw.py adds this directory to the analyser's library path.
                                        # Keep glibc and its loader from the hardware runner.
                                        printf '%s\\n' "$dependencies" |
                                            while read -r soname arrow path rest; do
                                                [ "$arrow" = '=>' ] || continue
                                                case "$path" in
                                                    /*) ;;
                                                    *) echo "Cannot resolve $soname in the build image" >&2; exit 1 ;;
                                                esac
                                                case "$soname" in
                                                    libc.so.*|libm.so.*|libmvec.so.*|libpthread.so.*|libdl.so.*|librt.so.*)
                                                        continue ;;
                                                esac
                                                cp --remove-destination -L -- "$path" "$soname"
                                            done
                                    '''
                                }
                            }
                        }

                        stage('Verif HW random') {
                            steps {
                                dir("${REPO_NAME}/submodules/SP800-90B_EntropyAssessment/cpp") {
                                    sh '''
                                        set -eu
                                        export LD_LIBRARY_PATH="$PWD${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
                                        ldd_status=0
                                        dependencies=$(ldd -r ./ea_iid 2>&1) || ldd_status=$?
                                        printf '%s\\n' "$dependencies"
                                        if [ "$ldd_status" -ne 0 ] ||
                                            printf '%s\\n' "$dependencies" | grep -Eq 'not found|undefined symbol'; then
                                            exit 1
                                        fi
                                    '''
                                }
                                dir("${REPO_NAME}/tests") {
                                    withTools(params.TOOLS_VERSION) {
                                        createVenv(reqFile: "requirements.txt")
                                        withVenv {
                                            xcoreBuild(archiveBins: false)
                                            // withXTAG needs xtagctl, which is internal to XMOS, so it
                                            // is not in the public tests/requirements.txt
                                            sh "pip install git+ssh://git@github0.xmos.com/xmos-int/xtagctl.git@v3.0.0"
                                            withXTAG(["XCORE-AI-EXPLORER"]) { xtagIds ->
                                                sh "pytest -k _hw -vv -s test_hw.py --adapter-id ${xtagIds[0]} --junitxml=pytest_result.xml"
                                            }
                                        }
                                    }
                                }
                            }
                            post {
                                always {
                                    junit "${REPO_NAME}/tests/**/pytest_*.xml"
                                }
                            }
                        }

                        stage("Archive sandbox") {
                            steps {
                                archiveSandbox(REPO_NAME)
                            }
                        }
                    }
                    post {
                        cleanup {
                            xcoreCleanSandbox()
                        }
                    }
                } // stage Test HW
            } // parallel
        }

        stage('🚀 Release') {
            when {
                expression { triggerRelease.isReleasable() }
            }
            steps {
                triggerRelease()
            }
        }
    }
} // pipeline

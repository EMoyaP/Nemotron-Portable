ARG BASE
FROM ${BASE}
WORKDIR /fixture
COPY pom.xml ./
COPY src/ src/
RUN mkdir -p /opt/ugia/maven-repo && mvn -B -ntp -Dmaven.repo.local=/opt/ugia/maven-repo package && rm -rf /fixture/target && chmod -R a+rX /opt/ugia/maven-repo

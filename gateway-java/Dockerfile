# Phase 2 Spring Boot 3 企业业务网关多阶段镜像
ARG MAVEN_IMAGE=docker.1ms.run/library/maven:3.9-eclipse-temurin-21-alpine
ARG JRE_IMAGE=docker.1ms.run/library/eclipse-temurin:21-jre-alpine

FROM ${MAVEN_IMAGE} AS builder
WORKDIR /app
COPY pom.xml .
RUN mvn -B -q dependency:go-offline
COPY src ./src
RUN mvn -B -q package -DskipTests

FROM ${JRE_IMAGE}
WORKDIR /app
COPY --from=builder /app/target/*.jar app.jar
EXPOSE 8090
ENTRYPOINT ["java", "-jar", "app.jar"]

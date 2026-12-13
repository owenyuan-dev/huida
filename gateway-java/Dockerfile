# ============================================================
# Huida（慧答）v2 Java 企业业务治理核心多阶段非 root 生产镜像
# Spring Boot 3.4 WebFlux + HikariCP JDBC + Reactive Redis Lua
# ============================================================
ARG MAVEN_IMAGE=docker.1ms.run/library/maven:3.9-eclipse-temurin-21-alpine
ARG JRE_IMAGE=docker.1ms.run/library/eclipse-temurin:21-jre-alpine

FROM ${MAVEN_IMAGE} AS builder
WORKDIR /app
COPY pom.xml .
RUN mvn -B -q dependency:go-offline
COPY src ./src
RUN mvn -B -q package -DskipTests

FROM ${JRE_IMAGE} AS runtime
WORKDIR /app

RUN apk add --no-cache curl \
    && addgroup -S -g 10001 huida \
    && adduser -S -u 10001 -G huida huida

COPY --from=builder --chown=huida:huida /app/target/*.jar app.jar

USER huida

ENV JAVA_OPTS="-XX:MaxRAMPercentage=75.0 -Djava.security.egd=file:/dev/./urandom"
EXPOSE 8090

HEALTHCHECK --interval=10s --timeout=5s --start-period=20s --retries=5 \
    CMD curl -fsS http://127.0.0.1:8090/api/gateway/health || exit 1

ENTRYPOINT ["sh", "-c", "exec java $JAVA_OPTS -jar /app/app.jar"]

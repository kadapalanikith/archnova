/* Generated from openapi/openapi.json by scripts/generate-types.mjs. Do not edit. */
export type paths = {
    "/api/v1/auth/login": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Login */
        post: operations["login_api_v1_auth_login_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auth/logout": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Logout */
        post: operations["logout_api_v1_auth_logout_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auth/logout-all": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Logout All */
        post: operations["logout_all_api_v1_auth_logout_all_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auth/password-reset/confirm": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Confirm Password Reset */
        post: operations["confirm_password_reset_api_v1_auth_password_reset_confirm_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auth/password-reset/request": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Request Password Reset
         * @description Always 202, whether or not the email has an account.
         */
        post: operations["request_password_reset_api_v1_auth_password_reset_request_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auth/refresh": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Refresh */
        post: operations["refresh_api_v1_auth_refresh_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/auth/register": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Register */
        post: operations["register_api_v1_auth_register_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/contact": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Send Message
         * @description Store a message from the website's contact form.
         *
         *     A filled-in honeypot field gets the same response but nothing is stored,
         *     so automated senders cannot tell they were filtered.
         */
        post: operations["send_message_api_v1_contact_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/generation/normalize": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Normalize Route
         * @description Turn the brief and preferences into a room programme with conflicts listed.
         *
         *     `feasible` is false when mandatory items conflict; the conflicts are
         *     reported, never resolved by the server.
         */
        post: operations["normalize_route_api_v1_generation_normalize_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/geometry/analyze": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Analyze Design Route
         * @description Derived geometry and validation report for a design document.
         */
        post: operations["analyze_design_route_api_v1_geometry_analyze_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/geometry/operations": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Apply Operations Route
         * @description Apply operations to a copy of the document (atomically). Always 200 for a
         *     well-formed request: ``status`` says whether the change was applied,
         *     rejected by the policy, or invalid (and the original document is returned).
         */
        post: operations["apply_operations_route_api_v1_geometry_operations_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/geometry/plot-shape": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Build Plot Shape */
        post: operations["build_plot_shape_api_v1_geometry_plot_shape_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/geometry/rules": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Rules
         * @description Every check the engine can report, with its category and basis.
         */
        get: operations["list_rules_api_v1_geometry_rules_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/geometry/site": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Analyze Site Route
         * @description Plot geometry (edges, sides, bearings) and the buildable area.
         */
        post: operations["analyze_site_route_api_v1_geometry_site_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/health": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Health
         * @description Liveness probe: the process is up. Does not touch the database.
         */
        get: operations["health_api_v1_health_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/health/ready": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Ready
         * @description Readiness probe: the database answers.
         */
        get: operations["ready_api_v1_health_ready_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/me": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Me */
        get: operations["get_me_api_v1_me_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /** Update Me */
        patch: operations["update_me_api_v1_me_patch"];
        trace?: never;
    };
    "/api/v1/me/password": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Change Password
         * @description Change password; signs out every other session.
         */
        post: operations["change_password_api_v1_me_password_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Projects */
        get: operations["list_projects_api_v1_projects_get"];
        put?: never;
        /** Create Project */
        post: operations["create_project_api_v1_projects_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Project */
        get: operations["get_project_api_v1_projects__project_id__get"];
        put?: never;
        post?: never;
        /** Delete Project */
        delete: operations["delete_project_api_v1_projects__project_id__delete"];
        options?: never;
        head?: never;
        /** Update Project */
        patch: operations["update_project_api_v1_projects__project_id__patch"];
        trace?: never;
    };
    "/api/v1/projects/{project_id}/duplicate": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Duplicate Project */
        post: operations["duplicate_project_api_v1_projects__project_id__duplicate_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/floors": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Floors */
        get: operations["get_floors_api_v1_projects__project_id__floors_get"];
        /** Put Floors */
        put: operations["put_floors_api_v1_projects__project_id__floors_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/requirements": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Requirements */
        get: operations["get_requirements_api_v1_projects__project_id__requirements_get"];
        /** Put Requirements */
        put: operations["put_requirements_api_v1_projects__project_id__requirements_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/site": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Site */
        get: operations["get_site_api_v1_projects__project_id__site_get"];
        /** Put Site */
        put: operations["put_site_api_v1_projects__project_id__site_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/site/analysis": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Project Site Analysis
         * @description Plot geometry and buildable area of the project's saved site.
         */
        get: operations["project_site_analysis_api_v1_projects__project_id__site_analysis_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/versions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Versions */
        get: operations["list_versions_api_v1_projects__project_id__versions_get"];
        put?: never;
        /** Create Version */
        post: operations["create_version_api_v1_projects__project_id__versions_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/versions/{version_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Version */
        get: operations["get_version_api_v1_projects__project_id__versions__version_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/versions/{version_id}/analysis": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Project Version Analysis
         * @description Analyse a saved design version. If the project has requirements, room
         *     counts are compared with them (``programme.room_count``).
         */
        get: operations["project_version_analysis_api_v1_projects__project_id__versions__version_id__analysis_get"];
        put?: never;
        /**
         * Project Version Analysis With Options
         * @description As the GET, with analysis options (room minimums, restrictions, thresholds).
         */
        post: operations["project_version_analysis_with_options_api_v1_projects__project_id__versions__version_id__analysis_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/versions/{version_id}/restore": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Restore Version */
        post: operations["restore_version_api_v1_projects__project_id__versions__version_id__restore_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
};
export type webhooks = Record<string, never>;
export type components = {
    schemas: {
        /** AccessibilityPreference */
        AccessibilityPreference: {
            /**
             * Bedroomonentrancefloor
             * @default false
             */
            bedroomOnEntranceFloor: boolean;
            /** Mindoorwidthmm */
            minDoorWidthMm?: number | null;
            priority: components["schemas"]["Priority"];
            /**
             * Stepfreeentrance
             * @default false
             */
            stepFreeEntrance: boolean;
        };
        /** AdditionalRoom */
        AdditionalRoom: {
            /**
             * Count
             * @default 1
             */
            count: number;
            type: components["schemas"]["RoomType"];
        };
        /** AddOpening */
        AddOpening: {
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            op: "addOpening";
            opening: components["schemas"]["Opening"];
        };
        /** AddRoom */
        AddRoom: {
            /**
             * Createwalls
             * @description Add walls along every stretch of the new room's boundary that has none.
             * @default false
             */
            createWalls: boolean;
            /** Floorid */
            floorId: string;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            op: "addRoom";
            room: components["schemas"]["Room"];
        };
        /** AddWall */
        AddWall: {
            /** Floorid */
            floorId: string;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            op: "addWall";
            wall: components["schemas"]["Wall"];
        };
        /** Adjacency */
        Adjacency: {
            /** Connections */
            connections: components["schemas"]["ConnectionKind"][];
            /** Openingids */
            openingIds: string[];
            /** Roomid */
            roomId: string;
            /** Sharedlengthmm */
            sharedLengthMm: number;
        };
        /**
         * AdjacencyPreference
         * @description Every room of ``room_type`` relates to a room of ``other_type``.
         *
         *     For ``apart`` it is every pair. The same type on both sides means rooms of
         *     that type relative to each other (e.g. bedrooms apart).
         */
        AdjacencyPreference: {
            otherType: components["schemas"]["RoomType"];
            priority: components["schemas"]["Priority"];
            relation: components["schemas"]["Relation"];
            roomType: components["schemas"]["RoomType"];
        };
        /** AnalysisOptions */
        AnalysisOptions: {
            /**
             * Minusablewidthmm
             * @description ArchNova default: buildable regions narrower than this are flagged.
             * @default 1000
             */
            minUsableWidthMm: number;
            /**
             * Minwallsegmentmm
             * @description ArchNova default: shortest wall pier left beside an opening.
             * @default 100
             */
            minWallSegmentMm: number;
            /** Restrictions */
            restrictions?: components["schemas"]["RestrictionZone"][];
            /** Roomrules */
            roomRules?: components["schemas"]["RoomDimensionRule"][];
        };
        /**
         * Anchor
         * @description Which point of a rectangle stays put when it is resized.
         * @enum {string}
         */
        Anchor: "sw" | "s" | "se" | "w" | "center" | "e" | "nw" | "n" | "ne";
        /**
         * ApplyChanges
         * @description Replays recorded element changes; used for undo and redo.
         */
        ApplyChanges: {
            /** Changes */
            changes: components["schemas"]["ElementChange"][];
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            op: "applyChanges";
        };
        /**
         * AreaSummary
         * @description Net room areas (walls and circulation not included).
         */
        AreaSummary: {
            /** Buildablefootprintm2 */
            buildableFootprintM2?: number | null;
            /**
             * Estimatedminaream2
             * @description Every room at its smallest stated or default size, plus stairs.
             */
            estimatedMinAreaM2: number;
            /**
             * Floorareacapacitym2
             * @description Footprint x floors at or above ground, within any floor-area limit.
             */
            floorAreaCapacityM2?: number | null;
            /**
             * Mandatoryminaream2
             * @description Sum of mandatory minimum areas only.
             */
            mandatoryMinAreaM2: number;
            /** Targetaream2 */
            targetAreaM2: number;
        };
        /** AuthResponse */
        AuthResponse: {
            tokens: components["schemas"]["TokenPair"];
            user: components["schemas"]["UserOut"];
        };
        /**
         * Basis
         * @description Where a rule's threshold comes from.
         * @enum {string}
         */
        Basis: "geometric_fact" | "user_input" | "archnova_default";
        /** Body_project_version_analysis_with_options_api_v1_projects__project_id__versions__version_id__analysis_post */
        Body_project_version_analysis_with_options_api_v1_projects__project_id__versions__version_id__analysis_post: {
            options: components["schemas"]["AnalysisOptions"];
        };
        /** Bounds */
        Bounds: {
            /** Depthmm */
            depthMm: number;
            /** Maxx */
            maxX: number;
            /** Maxy */
            maxY: number;
            /** Minx */
            minX: number;
            /** Miny */
            minY: number;
            /** Widthmm */
            widthMm: number;
        };
        /** BuildableArea */
        BuildableArea: {
            /** Aream2 */
            areaM2: number;
            /** Areamm2 */
            areaMm2: number;
            /**
             * Maxfootprintmm2
             * @description The smaller of the buildable area and the coverage limit.
             */
            maxFootprintMm2: number;
            /**
             * Maxgroundcoveragemm2
             * @description maxGroundCoverageRatio x plot area, when a limit is set.
             */
            maxGroundCoverageMm2: number | null;
            /**
             * Maxtotalfloorareamm2
             * @description maxFloorAreaRatio x plot area, when a limit is set.
             */
            maxTotalFloorAreaMm2: number | null;
            /** Method */
            method: string;
            /**
             * Plotratio
             * @description Buildable area / plot area.
             */
            plotRatio: number;
            /** Regions */
            regions: components["schemas"]["BuildableRegion"][];
            /** Restrictedareamm2 */
            restrictedAreaMm2: number;
            status: components["schemas"]["BuildableStatus"];
        };
        /** BuildableRegion */
        BuildableRegion: {
            /** Aream2 */
            areaM2: number;
            /** Areamm2 */
            areaMm2: number;
            /** Boundary */
            boundary: components["schemas"]["Point"][];
            /** Holes */
            holes: components["schemas"]["Point"][][];
            /**
             * Widthmm
             * @description Diameter of the largest circle that fits.
             */
            widthMm: number;
        };
        /**
         * BuildableStatus
         * @enum {string}
         */
        BuildableStatus: "ok" | "empty" | "invalid_plot";
        /** BuildingMetrics */
        BuildingMetrics: {
            /** Basements */
            basements: number;
            /** Definitions */
            definitions: string;
            /** Floorarearatio */
            floorAreaRatio: number | null;
            /** Floorsatoraboveground */
            floorsAtOrAboveGround: number;
            /**
             * Groundcoveragemm2
             * @description Area covered by the enclosed parts of any floor at or above ground.
             */
            groundCoverageMm2: number;
            /** Groundcoverageratio */
            groundCoverageRatio: number | null;
            /**
             * Heightmm
             * @description Ground to top of the top floor plus parapet (flat roof) — eaves for sloped roofs, whose ridge is not modelled.
             */
            heightMm: number;
            /**
             * Totalfloorareamm2
             * @description Sum of enclosed areas of the floors at or above ground.
             */
            totalFloorAreaMm2: number;
        };
        /**
         * BuildingRequirements
         * @description The brief. Counts are for the whole building, across all floors.
         */
        BuildingRequirements: {
            /** Additionalrooms */
            additionalRooms?: components["schemas"]["AdditionalRoom"][];
            /**
             * Attachedbathrooms
             * @default 1
             */
            attachedBathrooms: number;
            /**
             * Balconies
             * @default 0
             */
            balconies: number;
            /**
             * Bathrooms
             * @default 2
             */
            bathrooms: number;
            /**
             * Bedrooms
             * @default 2
             */
            bedrooms: number;
            /** Customrooms */
            customRooms?: components["schemas"]["CustomRoom"][];
            /** @default separate */
            dining: components["schemas"]["DiningArrangement"];
            kitchen?: components["schemas"]["KitchenRequirement"];
            /**
             * Livingrooms
             * @default 1
             */
            livingRooms: number;
            /**
             * Notes
             * @default
             */
            notes: string;
            parking?: components["schemas"]["ParkingRequirement"];
            /** @default internal */
            staircase: components["schemas"]["StaircaseKind"];
        };
        /**
         * ChangeAction
         * @enum {string}
         */
        ChangeAction: "add" | "remove" | "update";
        /** ChangePasswordRequest */
        ChangePasswordRequest: {
            /** Currentpassword */
            currentPassword: string;
            /** Newpassword */
            newPassword: string;
        };
        /** CirculationSummary */
        CirculationSummary: {
            /** Checked */
            checked: boolean;
            /** Reachableroomids */
            reachableRoomIds: string[];
            /** Unreachableroomids */
            unreachableRoomIds: string[];
        };
        /**
         * CombinedType
         * @description Rooms planned with a dining area inside. Only the programme knows them: in a
         *     design, and for preferences, they are still a living room and a kitchen.
         * @enum {string}
         */
        CombinedType: "living_with_dining" | "kitchen_with_dining";
        /**
         * ConnectionKind
         * @enum {string}
         */
        ConnectionKind: "door" | "passage" | "open" | "wall";
        /**
         * ConstraintSource
         * @enum {string}
         */
        ConstraintSource: "user" | "regulation";
        /** ConstructionCap */
        ConstructionCap: {
            /** Derivation */
            derivation: string;
            /** Maxbuiltupaream2 */
            maxBuiltUpAreaM2: number;
            priority: components["schemas"]["Priority"];
        };
        /**
         * ConstructionLimit
         * @description A cap on total built-up area, given directly or as budget / cost rate.
         */
        ConstructionLimit: {
            /** Budgetamount */
            budgetAmount?: number | null;
            /** Costperm2 */
            costPerM2?: number | null;
            /** Currency */
            currency?: string | null;
            /** Maxbuiltupaream2 */
            maxBuiltUpAreaM2?: number | null;
            priority: components["schemas"]["Priority"];
        };
        /** ContactAccepted */
        ContactAccepted: {
            /**
             * Received
             * @default true
             */
            received: boolean;
        };
        /** ContactRequest */
        ContactRequest: {
            /**
             * Email
             * Format: email
             */
            email: string;
            /** Message */
            message: string;
            /** Name */
            name: string;
            /** @default general */
            topic: components["schemas"]["ContactTopic"];
            /**
             * Website
             * @default
             */
            website: string;
        };
        /**
         * ContactTopic
         * @enum {string}
         */
        ContactTopic: "general" | "early_access" | "professional" | "privacy" | "support";
        /** CornerIn */
        CornerIn: {
            /** X */
            x: number;
            /** Y */
            y: number;
        };
        /** CustomRoom */
        CustomRoom: {
            /** Approxareasqm */
            approxAreaSqm?: number | null;
            /**
             * Count
             * @default 1
             */
            count: number;
            /** Name */
            name: string;
        };
        /**
         * DaylightNeed
         * @enum {string}
         */
        DaylightNeed: "exterior_window" | "cross_ventilation";
        /** DaylightPreference */
        DaylightPreference: {
            need: components["schemas"]["DaylightNeed"];
            priority: components["schemas"]["Priority"];
            /** Roomtypes */
            roomTypes: components["schemas"]["RoomType"][];
        };
        /** DesignAnalysis */
        DesignAnalysis: {
            buildable: components["schemas"]["BuildableArea"];
            circulation: components["schemas"]["CirculationSummary"];
            /** Floors */
            floors: components["schemas"]["FloorGeometry"][];
            metrics: components["schemas"]["BuildingMetrics"];
            plot: components["schemas"]["PlotGeometry"];
            report: components["schemas"]["ValidationReport"];
            /** Schemaversion */
            schemaVersion: string;
        };
        /** DesignAnalysisIn */
        DesignAnalysisIn: {
            /** Document */
            document: {
                [key: string]: unknown;
            };
            options?: components["schemas"]["AnalysisOptions"];
        };
        /**
         * DesignConstraints
         * @description Limits the design must respect. All optional; unset means unconstrained.
         *
         *     ``source`` records whether the values came from the user or from a
         *     (user-confirmed) local regulation, so the UI can explain them.
         */
        DesignConstraints: {
            /** Maxfloorarearatio */
            maxFloorAreaRatio?: number | null;
            /** Maxfloors */
            maxFloors?: number | null;
            /** Maxgroundcoverageratio */
            maxGroundCoverageRatio?: number | null;
            /** Maxheightmm */
            maxHeightMm?: number | null;
            /** @default user */
            source: components["schemas"]["ConstraintSource"];
        };
        /** DesignPreferences */
        DesignPreferences: {
            accessibility?: components["schemas"]["AccessibilityPreference"] | null;
            /** Adjacency */
            adjacency?: components["schemas"]["AdjacencyPreference"][];
            construction?: components["schemas"]["ConstructionLimit"] | null;
            /** Daylight */
            daylight?: components["schemas"]["DaylightPreference"][];
            /** Floors */
            floors?: components["schemas"]["FloorPreference"][];
            /** @description Keep bedrooms and their bathrooms away from the entrance and living areas. */
            privacy?: components["schemas"]["Priority"] | null;
            /** Sizes */
            sizes?: components["schemas"]["SizePreference"][];
            vastu?: components["schemas"]["VastuPreferences"];
        };
        /** Dimensions */
        Dimensions: {
            /** Aream2 */
            areaM2: number;
            /** Areamm2 */
            areaMm2: number;
            /** Lengthmm */
            lengthMm: number;
            /**
             * Widthmm
             * @description Shorter side of the bounding rectangle on the room axis.
             */
            widthMm: number;
        };
        /**
         * DiningArrangement
         * @enum {string}
         */
        DiningArrangement: "separate" | "with_living" | "with_kitchen" | "none";
        /**
         * Direction
         * @description A zone of the plot relative to true north (Vastu's eight zones + centre).
         * @enum {string}
         */
        Direction: "N" | "NE" | "E" | "SE" | "S" | "SW" | "W" | "NW" | "C";
        /**
         * DirectionPreference
         * @description Rooms of this type in one of ``zones``: a preference the user states.
         */
        DirectionPreference: {
            priority: components["schemas"]["Priority"];
            roomType: components["schemas"]["RoomType"];
            /** Zones */
            zones: components["schemas"]["Direction"][];
        };
        /**
         * DoorOperation
         * @enum {string}
         */
        DoorOperation: "hinged_single" | "hinged_double" | "sliding" | "folding";
        /** DoorSpec */
        DoorSpec: {
            /** @default start */
            hingeEnd: components["schemas"]["WallEnd"];
            /**
             * Ismainentrance
             * @default false
             */
            isMainEntrance: boolean;
            /** @default hinged_single */
            operation: components["schemas"]["DoorOperation"];
            /** @default left */
            swingSide: components["schemas"]["WallSide"];
        };
        /** EdgeSetback */
        EdgeSetback: {
            /** Distancemm */
            distanceMm: number;
            /** Edgeindex */
            edgeIndex: number;
        };
        /** ElementChange */
        ElementChange: {
            action: components["schemas"]["ChangeAction"];
            /** After */
            after?: {
                [key: string]: unknown;
            } | null;
            /** Before */
            before?: {
                [key: string]: unknown;
            } | null;
            /**
             * Collection
             * @enum {string}
             */
            collection: "rooms" | "walls" | "openings" | "staircases" | "furniture" | "floors";
            /**
             * Floorid
             * @description Null for floors themselves.
             */
            floorId: string | null;
            /** Id */
            id: string;
            /**
             * Index
             * @description Position in the collection.
             */
            index: number;
        };
        /**
         * ElementKind
         * @enum {string}
         */
        ElementKind: "site" | "plot_edge" | "restriction" | "building" | "floor" | "room" | "wall" | "opening" | "staircase" | "furniture";
        /** ElementRef */
        ElementRef: {
            /** Floorid */
            floorId?: string | null;
            /** Id */
            id: string;
            kind: components["schemas"]["ElementKind"];
        };
        /** EntrancePreference */
        EntrancePreference: {
            priority: components["schemas"]["Priority"];
            /** Zones */
            zones: components["schemas"]["Direction"][];
        };
        /** FloorGeometry */
        FloorGeometry: {
            /** Elevationmm */
            elevationMm: number;
            /**
             * Enclosedareamm2
             * @description As gross, excluding balconies, terraces, gardens and parking.
             */
            enclosedAreaMm2: number;
            /** Footprint */
            footprint: components["schemas"]["BuildableRegion"][];
            /**
             * Grossareamm2
             * @description Union of rooms and wall bodies.
             */
            grossAreaMm2: number;
            /** Heightmm */
            heightMm: number;
            /** Id */
            id: string;
            /** Level */
            level: number;
            /** Name */
            name: string;
            /** Openings */
            openings: components["schemas"]["OpeningGeometry"][];
            /** Rooms */
            rooms: components["schemas"]["RoomGeometry"][];
            /** Staircases */
            staircases: components["schemas"]["StairGeometry"][];
            /** Topelevationmm */
            topElevationMm: number;
            /** Walls */
            walls: components["schemas"]["WallGeometry"][];
        };
        /** FloorIn */
        FloorIn: {
            /** Heightmm */
            heightMm: number;
            /** Level */
            level: number;
            /** Name */
            name: string;
        };
        /** FloorOut */
        FloorOut: {
            /** Heightmm */
            heightMm: number;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Level */
            level: number;
            /** Name */
            name: string;
        };
        /**
         * FloorPreference
         * @description The levels on which rooms of one type may be placed.
         */
        FloorPreference: {
            /** Levels */
            levels: number[];
            priority: components["schemas"]["Priority"];
            roomType: components["schemas"]["RoomType"];
        };
        /**
         * FloorsIn
         * @description The complete floor programme; replaces the previous one.
         */
        FloorsIn: {
            /** Floors */
            floors: components["schemas"]["FloorIn"][];
        };
        /** FloorsOut */
        FloorsOut: {
            /** Floors */
            floors: components["schemas"]["FloorOut"][];
        };
        /** HealthResponse */
        HealthResponse: {
            /** Designschemaversion */
            designSchemaVersion: string;
            /**
             * Status
             * @constant
             */
            status: "ok";
        };
        /** HTTPValidationError */
        HTTPValidationError: {
            /** Detail */
            detail?: components["schemas"]["ValidationError"][];
        };
        /** Issue */
        Issue: {
            category: components["schemas"]["IssueCategory"];
            /** Elements */
            elements: components["schemas"]["ElementRef"][];
            /**
             * Id
             * @description Stable for the same rule and elements; used to diff reports.
             */
            id: string;
            /** @description Where to show a marker, if any. */
            location?: components["schemas"]["Point"] | null;
            /** Measurements */
            measurements?: components["schemas"]["Measurement"][];
            /** Message */
            message: string;
            /** Ruleid */
            ruleId: string;
            severity: components["schemas"]["Severity"];
            /** Suggestion */
            suggestion?: string | null;
        };
        /**
         * IssueCategory
         * @enum {string}
         */
        IssueCategory: "geometry" | "user_requirement" | "design" | "regulation" | "structural";
        /**
         * JunctionKind
         * @enum {string}
         */
        JunctionKind: "corner" | "tee" | "continuation";
        /** KitchenRequirement */
        KitchenRequirement: {
            /**
             * Count
             * @default 1
             */
            count: number;
            /** @default closed */
            style: components["schemas"]["KitchenStyle"];
        };
        /**
         * KitchenStyle
         * @enum {string}
         */
        KitchenStyle: "closed" | "semi_open" | "open";
        /** LevelPlacement */
        LevelPlacement: {
            /** Levels */
            levels: number[];
            priority: components["schemas"]["Priority"];
            source: components["schemas"]["Source"];
        };
        /** LoginRequest */
        LoginRequest: {
            /**
             * Email
             * Format: email
             */
            email: string;
            /** Password */
            password: string;
        };
        /** LogoutRequest */
        LogoutRequest: {
            /** Refreshtoken */
            refreshToken: string;
        };
        /** Measurement */
        Measurement: {
            /** Name */
            name: string;
            /**
             * Unit
             * @description mm, mm2, m2, deg, ratio, count
             */
            unit: string;
            /** Value */
            value: number;
        };
        /** ModifyDimensions */
        ModifyDimensions: {
            /** Elementid */
            elementId: string;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            op: "modifyDimensions";
            /**
             * Values
             * @description camelCase dimension fields, e.g. {'thicknessMm': 230}. Allowed: rooms: ceilingHeightMm; walls: heightMm, thicknessMm; openings: heightMm, offsetMm, sillHeightMm, widthMm; staircases: riserHeightMm, treadDepthMm, widthMm; furniture: depthMm, heightMm, widthMm; floors: heightMm
             */
            values: {
                [key: string]: number;
            };
        };
        /** MoveOpening */
        MoveOpening: {
            /** Offsetmm */
            offsetMm: number;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            op: "moveOpening";
            /** Openingid */
            openingId: string;
            /**
             * Wallid
             * @description Move to another wall.
             */
            wallId?: string | null;
        };
        /** MoveRoom */
        MoveRoom: {
            /** Dxmm */
            dxMm: number;
            /** Dymm */
            dyMm: number;
            /**
             * Movewalls
             * @description Also move walls (with their openings) that bound only this room.
             * @default false
             */
            moveWalls: boolean;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            op: "moveRoom";
            /** Roomid */
            roomId: string;
        };
        /** NormalizeRequest */
        NormalizeRequest: {
            constraints?: components["schemas"]["DesignConstraints"] | null;
            /** Floors */
            floors: components["schemas"]["FloorIn"][];
            preferences?: components["schemas"]["DesignPreferences"];
            requirements: components["schemas"]["BuildingRequirements"];
            site?: components["schemas"]["Site"] | null;
        };
        /**
         * Opening
         * @description A door, window or passage hosted by a wall.
         *
         *     ``offsetMm`` is measured along the wall from its start point to the
         *     opening's near edge.
         */
        Opening: {
            door?: components["schemas"]["DoorSpec"] | null;
            /** Heightmm */
            heightMm: number;
            /** Id */
            id: string;
            kind: components["schemas"]["OpeningKind"];
            /** Offsetmm */
            offsetMm: number;
            /**
             * Sillheightmm
             * @default 0
             */
            sillHeightMm: number;
            /** Wallid */
            wallId: string;
            /** Widthmm */
            widthMm: number;
            window?: components["schemas"]["WindowSpec"] | null;
        };
        /** OpeningGeometry */
        OpeningGeometry: {
            center: components["schemas"]["Point"];
            /**
             * Connects
             * @description Room ids on either side; 'outside' for the exterior.
             */
            connects: string[];
            end: components["schemas"]["Point"];
            /** Endoffsetmm */
            endOffsetMm: number;
            /** Headheightmm */
            headHeightMm: number;
            /** Id */
            id: string;
            kind: components["schemas"]["OpeningKind"];
            /** Sillheightmm */
            sillHeightMm: number;
            start: components["schemas"]["Point"];
            /** Startoffsetmm */
            startOffsetMm: number;
            /** Wallid */
            wallId: string;
            /** Widthmm */
            widthMm: number;
        };
        /**
         * OpeningKind
         * @enum {string}
         */
        OpeningKind: "door" | "window" | "passage";
        /** OperationError */
        OperationError: {
            /** Code */
            code: string;
            /** Details */
            details?: {
                [key: string]: unknown;
            }[];
            /** Message */
            message: string;
            /** Operationindex */
            operationIndex: number | null;
        };
        /**
         * OperationPolicy
         * @enum {string}
         */
        OperationPolicy: "allow" | "reject_new_errors";
        /** OperationResult */
        OperationResult: {
            /** Affectedelementids */
            affectedElementIds: string[];
            /** @description Analysis of the resulting design (of the refused result when rejected). */
            analysis: components["schemas"]["DesignAnalysis"] | null;
            /** Applied */
            applied: boolean;
            /** Changes */
            changes: components["schemas"]["ElementChange"][];
            /**
             * Document
             * @description The resulting design if applied, otherwise the original, unchanged.
             */
            document: {
                [key: string]: unknown;
            };
            error: components["schemas"]["OperationError"] | null;
            /** Introducedissueids */
            introducedIssueIds: string[];
            /**
             * Inverse
             * @description Apply to the result to undo.
             */
            inverse: components["schemas"]["ApplyChanges"][];
            /** Notes */
            notes: string[];
            /** Resolvedissueids */
            resolvedIssueIds: string[];
            status: components["schemas"]["OperationStatus"];
        };
        /** OperationsIn */
        OperationsIn: {
            /** Document */
            document: {
                [key: string]: unknown;
            };
            /** Operations */
            operations: (components["schemas"]["AddRoom"] | components["schemas"]["RemoveRoom"] | components["schemas"]["MoveRoom"] | components["schemas"]["ResizeRoom"] | components["schemas"]["AddWall"] | components["schemas"]["RemoveWall"] | components["schemas"]["AddOpening"] | components["schemas"]["MoveOpening"] | components["schemas"]["RemoveOpening"] | components["schemas"]["ModifyDimensions"] | components["schemas"]["ApplyChanges"])[];
            options?: components["schemas"]["AnalysisOptions"];
            /** @default allow */
            policy: components["schemas"]["OperationPolicy"];
        };
        /**
         * OperationStatus
         * @enum {string}
         */
        OperationStatus: "applied" | "rejected" | "invalid";
        /** Page[ProjectOut] */
        Page_ProjectOut_: {
            /** Items */
            items: components["schemas"]["ProjectOut"][];
            /** Limit */
            limit: number;
            /** Offset */
            offset: number;
            /** Total */
            total: number;
        };
        /** Page[VersionSummary] */
        Page_VersionSummary_: {
            /** Items */
            items: components["schemas"]["VersionSummary"][];
            /** Limit */
            limit: number;
            /** Offset */
            offset: number;
            /** Total */
            total: number;
        };
        /** ParkingRequirement */
        ParkingRequirement: {
            /**
             * Cars
             * @default 1
             */
            cars: number;
            /**
             * Covered
             * @default true
             */
            covered: boolean;
            /**
             * Twowheelers
             * @default 0
             */
            twoWheelers: number;
        };
        /** PasswordResetConfirm */
        PasswordResetConfirm: {
            /** Newpassword */
            newPassword: string;
            /** Token */
            token: string;
        };
        /** PasswordResetRequest */
        PasswordResetRequest: {
            /**
             * Email
             * Format: email
             */
            email: string;
        };
        /** PlotEdge */
        PlotEdge: {
            /**
             * Depthmm
             * @description Plot depth measured inward, perpendicular to the edge.
             */
            depthMm: number;
            end: components["schemas"]["Point"];
            /**
             * Facing
             * @description Nearest of N, NE, E, SE, S, SW, W, NW.
             */
            facing: string;
            /** Index */
            index: number;
            /** Lengthmm */
            lengthMm: number;
            /**
             * Outwardbearingdeg
             * @description True-north bearing the edge faces.
             */
            outwardBearingDeg: number;
            /** Roadfacing */
            roadFacing: boolean;
            /** Roadwidthmm */
            roadWidthMm: number | null;
            /** Setbackmm */
            setbackMm: number;
            side: components["schemas"]["PlotSide"];
            start: components["schemas"]["Point"];
        };
        /** PlotGeometry */
        PlotGeometry: {
            /** Aream2 */
            areaM2: number;
            /** Areamm2 */
            areaMm2: number;
            /** Boundary */
            boundary: components["schemas"]["Point"][];
            bounds: components["schemas"]["Bounds"];
            /** Convex */
            convex: boolean;
            /** Edges */
            edges: components["schemas"]["PlotEdge"][];
            /** Frontedgeindex */
            frontEdgeIndex: number;
            /** Northangledeg */
            northAngleDeg: number;
            /** Perimetermm */
            perimeterMm: number;
            /** Simple */
            simple: boolean;
            /**
             * Truenorthboundary
             * @description The boundary in (east, north) coordinates: x = east, y = true north.
             */
            trueNorthBoundary: components["schemas"]["Point"][];
            /** Vertices */
            vertices: components["schemas"]["PlotVertex"][];
        };
        /**
         * PlotShapeIn
         * @description Build a canonical plot boundary. Rectangle: widthMm, depthMm.
         *     Tapered: widthMm (front), rearWidthMm, depthMm, rearOffsetMm.
         *     Polygon: corners in either winding.
         */
        PlotShapeIn: {
            /** Corners */
            corners?: components["schemas"]["CornerIn"][] | null;
            /** Depthmm */
            depthMm?: number | null;
            /**
             * Rearoffsetmm
             * @default 0
             */
            rearOffsetMm: number;
            /** Rearwidthmm */
            rearWidthMm?: number | null;
            /**
             * Shape
             * @enum {string}
             */
            shape: "rectangle" | "tapered" | "polygon";
            /** Widthmm */
            widthMm?: number | null;
        };
        /** PlotShapeOut */
        PlotShapeOut: {
            /**
             * Boundary
             * @description Counter-clockwise; use as site.boundary.
             */
            boundary: components["schemas"]["Point"][];
            /** Edgelabels */
            edgeLabels: string[];
            /** Reoriented */
            reoriented: boolean;
            /**
             * Sourceedges
             * @description For each boundary edge, the edge number in the order given.
             */
            sourceEdges: number[];
        };
        /**
         * PlotSide
         * @enum {string}
         */
        PlotSide: "front" | "rear" | "left" | "right";
        /** PlotVertex */
        PlotVertex: {
            /** Index */
            index: number;
            /** Interiorangledeg */
            interiorAngleDeg: number;
            point: components["schemas"]["Point"];
            /** Reflex */
            reflex: boolean;
        };
        /** Point */
        Point: {
            /** X */
            x: number;
            /** Y */
            y: number;
        };
        /**
         * PreferredUnits
         * @enum {string}
         */
        PreferredUnits: "metric" | "imperial";
        /**
         * Priority
         * @description How firmly an item must be met.
         *
         *     mandatory: a candidate that misses it is not offered.
         *     strong / optional: scored; strong weighs more than optional.
         * @enum {string}
         */
        Priority: "mandatory" | "strong" | "optional";
        /** Programme */
        Programme: {
            accessibility: components["schemas"]["AccessibilityPreference"] | null;
            area: components["schemas"]["AreaSummary"];
            /** Construction */
            construction: components["schemas"]["ConstructionCap"][];
            /** Daylight */
            daylight: components["schemas"]["DaylightPreference"][];
            /**
             * Feasible
             * @description No error issues: generation may start.
             */
            feasible: boolean;
            /** Floors */
            floors: components["schemas"]["FloorIn"][];
            /** Generatorversion */
            generatorVersion: string;
            /** Issues */
            issues: components["schemas"]["ProgrammeIssue"][];
            /**
             * Notes
             * @description Free text from the brief, not interpreted yet.
             */
            notes: string;
            privacy: components["schemas"]["Priority"] | null;
            /** Relations */
            relations: components["schemas"]["RelationTarget"][];
            /** Rooms */
            rooms: components["schemas"]["ProgrammeRoom"][];
            staircase: components["schemas"]["StaircaseNeed"];
            vastu: components["schemas"]["VastuPreferences"];
        };
        /** ProgrammeIssue */
        ProgrammeIssue: {
            /** Code */
            code: string;
            /** Message */
            message: string;
            /** Refs */
            refs?: string[];
            /** @description error: mandatory items conflict; generation stops. */
            severity: components["schemas"]["Severity"];
        };
        /** ProgrammeRoom */
        ProgrammeRoom: {
            /**
             * Attachedto
             * @description Bedroom id an attached bathroom opens from.
             */
            attachedTo?: string | null;
            /**
             * Id
             * @description Stable within the programme, e.g. 'bedroom-2'.
             */
            id: string;
            /**
             * Includesdining
             * @default false
             */
            includesDining: boolean;
            kitchenStyle?: components["schemas"]["KitchenStyle"] | null;
            /** Name */
            name: string;
            /** Placements */
            placements: components["schemas"]["LevelPlacement"][];
            /**
             * Planningtype
             * @description What the room is sized as: its type, or a combined type.
             */
            readonly planningType: components["schemas"]["RoomType"] | components["schemas"]["CombinedType"];
            /** @description Rooms from the brief are mandatory. */
            priority: components["schemas"]["Priority"];
            /** Sizes */
            sizes: components["schemas"]["SizeTarget"][];
            source: components["schemas"]["Source"];
            type: components["schemas"]["RoomType"];
        };
        /** ProjectCreate */
        ProjectCreate: {
            /** Description */
            description?: string | null;
            /** Name */
            name: string;
        };
        /** ProjectDuplicate */
        ProjectDuplicate: {
            /** Name */
            name?: string | null;
        };
        /** ProjectOut */
        ProjectOut: {
            /**
             * Createdat
             * Format: date-time
             */
            createdAt: string;
            /** Currentversionid */
            currentVersionId: string | null;
            /** Description */
            description: string | null;
            /** Floorcount */
            floorCount: number;
            /** Hasrequirements */
            hasRequirements: boolean;
            /** Hassite */
            hasSite: boolean;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Name */
            name: string;
            status: components["schemas"]["ProjectStatus"];
            /**
             * Updatedat
             * Format: date-time
             */
            updatedAt: string;
        };
        /**
         * ProjectSort
         * @enum {string}
         */
        ProjectSort: "updated" | "created" | "name";
        /**
         * ProjectStatus
         * @enum {string}
         */
        ProjectStatus: "draft" | "active" | "archived";
        /** ProjectUpdate */
        ProjectUpdate: {
            /** Description */
            description?: string | null;
            /** Name */
            name?: string | null;
            status?: components["schemas"]["ProjectStatus"] | null;
        };
        /** ReadinessResponse */
        ReadinessResponse: {
            /**
             * Database
             * @constant
             */
            database: "ok";
            /**
             * Status
             * @constant
             */
            status: "ok";
        };
        /** RefreshRequest */
        RefreshRequest: {
            /** Refreshtoken */
            refreshToken: string;
        };
        /** RegisterRequest */
        RegisterRequest: {
            /** Displayname */
            displayName: string;
            /**
             * Email
             * Format: email
             */
            email: string;
            /** Password */
            password: string;
        };
        /**
         * Relation
         * @enum {string}
         */
        Relation: "adjacent" | "connected" | "near" | "apart";
        /** RelationTarget */
        RelationTarget: {
            otherType: components["schemas"]["RoomType"];
            priority: components["schemas"]["Priority"];
            relation: components["schemas"]["Relation"];
            roomType: components["schemas"]["RoomType"];
            source: components["schemas"]["Source"];
        };
        /** RemoveOpening */
        RemoveOpening: {
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            op: "removeOpening";
            /** Openingid */
            openingId: string;
        };
        /** RemoveRoom */
        RemoveRoom: {
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            op: "removeRoom";
            /**
             * Removewalls
             * @description Also remove walls (and their openings) that bound only this room.
             * @default false
             */
            removeWalls: boolean;
            /** Roomid */
            roomId: string;
        };
        /** RemoveWall */
        RemoveWall: {
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            op: "removeWall";
            /** Wallid */
            wallId: string;
        };
        /** RequirementsIn */
        RequirementsIn: {
            requirements: components["schemas"]["BuildingRequirements"];
        };
        /** RequirementsOut */
        RequirementsOut: {
            requirements: components["schemas"]["BuildingRequirements"];
            /**
             * Updatedat
             * Format: date-time
             */
            updatedAt: string;
        };
        /** ResizeRoom */
        ResizeRoom: {
            /** @default sw */
            anchor: components["schemas"]["Anchor"];
            /**
             * Boundary
             * @description New boundary. Or give widthMm/depthMm for a rectangle.
             */
            boundary?: components["schemas"]["Point"][] | null;
            /** Depthmm */
            depthMm?: number | null;
            /**
             * @description discriminator enum property added by openapi-typescript
             * @enum {string}
             */
            op: "resizeRoom";
            /** Roomid */
            roomId: string;
            /**
             * Syncwalls
             * @description Rebuild walls that bound only this room on the new boundary; their openings keep their position along the wall where they still fit.
             * @default false
             */
            syncWalls: boolean;
            /** Widthmm */
            widthMm?: number | null;
        };
        /**
         * RestrictionZone
         * @description Part of the plot the user excludes from building (easement, well, tree…).
         */
        RestrictionZone: {
            /** Boundary */
            boundary: components["schemas"]["Point"][];
            /** Id */
            id: string;
            /** Label */
            label: string;
        };
        /**
         * RoadFrontage
         * @description A road running along one edge of the site boundary.
         */
        RoadFrontage: {
            /** Edgeindex */
            edgeIndex: number;
            /** Name */
            name?: string | null;
            /** Widthmm */
            widthMm: number;
        };
        /** Room */
        Room: {
            /** Boundary */
            boundary: components["schemas"]["Point"][];
            /** Ceilingheightmm */
            ceilingHeightMm?: number | null;
            /** Id */
            id: string;
            /** Name */
            name: string;
            type: components["schemas"]["RoomType"];
        };
        /**
         * RoomDimensionRule
         * @description A minimum room size supplied with the request.
         *
         *     ArchNova ships no minimum sizes of its own: values come from the user or
         *     from a regulation the user cites in ``reference``.
         */
        RoomDimensionRule: {
            /** Minclearaream2 */
            minClearAreaM2?: number | null;
            /** Minclearlengthmm */
            minClearLengthMm?: number | null;
            /** Minclearwidthmm */
            minClearWidthMm?: number | null;
            /** Reference */
            reference?: string | null;
            /**
             * Roomtypes
             * @description Empty means every room type.
             */
            roomTypes?: components["schemas"]["RoomType"][];
            /** @default user */
            source: components["schemas"]["RuleSource"];
        };
        /** RoomGeometry */
        RoomGeometry: {
            /** Adjacent */
            adjacent: components["schemas"]["Adjacency"][];
            /**
             * Axisdeg
             * @description Plan angle of the room's longest side.
             */
            axisDeg: number;
            /** @description As drawn: room boundaries follow wall centrelines. */
            centreline: components["schemas"]["Dimensions"];
            /** @description Inside wall faces (carpet area). */
            clear: components["schemas"]["Dimensions"];
            /** Clearboundary */
            clearBoundary: components["schemas"]["Point"][];
            /** @description Outside wall faces. */
            external: components["schemas"]["Dimensions"];
            /** Id */
            id: string;
            /** Name */
            name: string;
            /**
             * Openspace
             * @description Garden, parking, balcony or terrace.
             */
            openSpace: boolean;
            /** Perimetermm */
            perimeterMm: number;
            /** Rectangular */
            rectangular: boolean;
            /** Simple */
            simple: boolean;
            type: components["schemas"]["RoomType"];
            /**
             * Wallcoverageratio
             * @description Share of the boundary that has walls.
             */
            wallCoverageRatio: number;
            /** Withinbuildable */
            withinBuildable: boolean;
            /** Withinplot */
            withinPlot: boolean;
        };
        /**
         * RoomType
         * @enum {string}
         */
        RoomType: "living" | "dining" | "kitchen" | "master_bedroom" | "bedroom" | "guest_bedroom" | "children_bedroom" | "bathroom" | "toilet" | "pooja" | "study" | "utility" | "store" | "foyer" | "corridor" | "staircase" | "balcony" | "terrace" | "parking" | "garden" | "other";
        /** Rule */
        Rule: {
            basis: components["schemas"]["Basis"];
            category: components["schemas"]["IssueCategory"];
            /** Description */
            description: string;
            /** Id */
            id: string;
            severity: components["schemas"]["Severity"];
            /** Title */
            title: string;
        };
        /**
         * RuleSource
         * @enum {string}
         */
        RuleSource: "user" | "regulation";
        /** RulesOut */
        RulesOut: {
            /** Disclaimer */
            disclaimer: string;
            /** Engineversion */
            engineVersion: string;
            /** Rules */
            rules: components["schemas"]["Rule"][];
        };
        /**
         * Setbacks
         * @description Required open distance from each boundary edge.
         *
         *     ``perEdge`` overrides ``defaultMm`` for the listed edges.
         */
        Setbacks: {
            /**
             * Defaultmm
             * @default 0
             */
            defaultMm: number;
            /** Peredge */
            perEdge?: components["schemas"]["EdgeSetback"][];
        };
        /**
         * Severity
         * @enum {string}
         */
        Severity: "error" | "warning" | "info";
        /** Site */
        Site: {
            /** Boundary */
            boundary: components["schemas"]["Point"][];
            /**
             * Northangledeg
             * @default 0
             */
            northAngleDeg: number;
            /** Roads */
            roads?: components["schemas"]["RoadFrontage"][];
            setbacks?: components["schemas"]["Setbacks"];
        };
        /** SiteAnalysis */
        SiteAnalysis: {
            buildable: components["schemas"]["BuildableArea"];
            plot: components["schemas"]["PlotGeometry"];
            report: components["schemas"]["ValidationReport"];
        };
        /** SiteAnalysisIn */
        SiteAnalysisIn: {
            constraints?: components["schemas"]["DesignConstraints"];
            options?: components["schemas"]["AnalysisOptions"];
            site: components["schemas"]["Site"];
        };
        /**
         * SiteIn
         * @description The plot. ``site`` uses the canonical design schema's ``Site`` model,
         *     so the same validation applies here and in saved designs.
         */
        SiteIn: {
            constraints?: components["schemas"]["DesignConstraints"];
            site: components["schemas"]["Site"];
        };
        /** SiteOut */
        SiteOut: {
            constraints?: components["schemas"]["DesignConstraints"];
            site: components["schemas"]["Site"];
            /**
             * Updatedat
             * Format: date-time
             */
            updatedAt: string;
        };
        /**
         * SizeKind
         * @enum {string}
         */
        SizeKind: "min_width_mm" | "min_area_m2" | "target_area_m2" | "max_area_m2";
        /**
         * SizePreference
         * @description Sizes for every room of one type. At least one value is required.
         */
        SizePreference: {
            /** Maxaream2 */
            maxAreaM2?: number | null;
            /** Minaream2 */
            minAreaM2?: number | null;
            /** Minwidthmm */
            minWidthMm?: number | null;
            priority: components["schemas"]["Priority"];
            roomType: components["schemas"]["RoomType"];
            /** Targetaream2 */
            targetAreaM2?: number | null;
        };
        /** SizeTarget */
        SizeTarget: {
            kind: components["schemas"]["SizeKind"];
            priority: components["schemas"]["Priority"];
            source: components["schemas"]["Source"];
            /** Value */
            value: number;
        };
        /**
         * Source
         * @enum {string}
         */
        Source: "brief" | "preference" | "practical" | "archnova_default";
        /**
         * StaircaseKind
         * @enum {string}
         */
        StaircaseKind: "internal" | "external" | "none";
        /** StaircaseNeed */
        StaircaseNeed: {
            kind: components["schemas"]["StaircaseKind"];
            /** Levels */
            levels: number[];
            /** Required */
            required: boolean;
        };
        /** StairGeometry */
        StairGeometry: {
            /** Actualrisermm */
            actualRiserMm: number | null;
            /** Arrivalroomids */
            arrivalRoomIds: string[];
            /**
             * Fits
             * @description Flights fit the footprint (null if not checkable).
             */
            fits: boolean | null;
            /** Footprintareamm2 */
            footprintAreaMm2: number;
            /** Fromlevel */
            fromLevel: number;
            /** Id */
            id: string;
            /** Risemm */
            riseMm: number | null;
            /** Risers */
            risers: number | null;
            /** Tolevel */
            toLevel: number;
            /** Totalgoingmm */
            totalGoingMm: number | null;
            /** Treads */
            treads: number | null;
            type: components["schemas"]["StairType"];
        };
        /**
         * StairType
         * @enum {string}
         */
        StairType: "straight" | "l_shaped" | "u_shaped" | "spiral";
        /** TokenPair */
        TokenPair: {
            /** Accesstoken */
            accessToken: string;
            /**
             * Accesstokenexpiresat
             * Format: date-time
             */
            accessTokenExpiresAt: string;
            /** Refreshtoken */
            refreshToken: string;
            /**
             * Refreshtokenexpiresat
             * Format: date-time
             */
            refreshTokenExpiresAt: string;
            /**
             * Tokentype
             * @default bearer
             * @constant
             */
            tokenType: "bearer";
        };
        /** UpdateProfileRequest */
        UpdateProfileRequest: {
            /** Displayname */
            displayName?: string | null;
            preferredUnits?: components["schemas"]["PreferredUnits"] | null;
        };
        /** UserOut */
        UserOut: {
            /**
             * Createdat
             * Format: date-time
             */
            createdAt: string;
            /** Displayname */
            displayName: string;
            /** Email */
            email: string;
            /** Emailverified */
            emailVerified: boolean;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            preferredUnits: components["schemas"]["PreferredUnits"];
        };
        /** ValidationError */
        ValidationError: {
            /** Context */
            ctx?: Record<string, never>;
            /** Input */
            input?: unknown;
            /** Location */
            loc: (string | number)[];
            /** Message */
            msg: string;
            /** Error Type */
            type: string;
        };
        /** ValidationReport */
        ValidationReport: {
            /**
             * Disclaimer
             * @default Geometric validation only. ArchNova checks the geometry and the limits you entered. It does not know or check any jurisdiction's building regulations, and its results are not architectural or structural approval. Have the design reviewed by a licensed architect and a structural engineer.
             */
            disclaimer: string;
            /**
             * Engineversion
             * @default 1.0.0
             */
            engineVersion: string;
            /**
             * Geometryvalid
             * @description No geometry errors. Says nothing about regulations or structure.
             */
            geometryValid: boolean;
            /** Issues */
            issues: components["schemas"]["Issue"][];
            summary: components["schemas"]["ValidationSummary"];
        };
        /** ValidationSummary */
        ValidationSummary: {
            /** Bycategory */
            byCategory: {
                [key: string]: number;
            };
            /** Errors */
            errors: number;
            /** Infos */
            infos: number;
            /** Warnings */
            warnings: number;
        };
        /**
         * VastuPreferences
         * @description Only the user's own direction preferences; ArchNova ships no Vastu rules.
         */
        VastuPreferences: {
            /**
             * Enabled
             * @default false
             */
            enabled: boolean;
            entrance?: components["schemas"]["EntrancePreference"] | null;
            /** Placements */
            placements?: components["schemas"]["DirectionPreference"][];
        };
        /**
         * VersionCreate
         * @description Save a new design version.
         *
         *     ``baseVersionId`` must be the project's current version (``null`` for the
         *     first save). If someone saved in between, the request fails with 409 and
         *     nothing is overwritten.
         */
        VersionCreate: {
            /** Baseversionid */
            baseVersionId: string | null;
            /** Document */
            document: {
                [key: string]: unknown;
            };
            /** Message */
            message?: string | null;
            /** @default manual */
            source: components["schemas"]["VersionSource"];
        };
        /** VersionOut */
        VersionOut: {
            /**
             * Createdat
             * Format: date-time
             */
            createdAt: string;
            /** Createdby */
            createdBy: string | null;
            /**
             * Document
             * @description The design, upgraded to the current schema version.
             */
            document: {
                [key: string]: unknown;
            };
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Iscurrent */
            isCurrent: boolean;
            /** Message */
            message: string | null;
            /** Parentversionid */
            parentVersionId: string | null;
            /** Restoredfromversionid */
            restoredFromVersionId: string | null;
            /**
             * Schemaversion
             * @description Schema version the document was saved with.
             */
            schemaVersion: string;
            source: components["schemas"]["VersionSource"];
            /** Versionnumber */
            versionNumber: number;
        };
        /** VersionRestore */
        VersionRestore: {
            /** Baseversionid */
            baseVersionId: string | null;
            /** Message */
            message?: string | null;
        };
        /**
         * VersionSource
         * @enum {string}
         */
        VersionSource: "manual" | "generator" | "assistant" | "import" | "restore" | "duplicate";
        /** VersionSummary */
        VersionSummary: {
            /**
             * Createdat
             * Format: date-time
             */
            createdAt: string;
            /** Createdby */
            createdBy: string | null;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            /** Iscurrent */
            isCurrent: boolean;
            /** Message */
            message: string | null;
            /** Parentversionid */
            parentVersionId: string | null;
            /** Restoredfromversionid */
            restoredFromVersionId: string | null;
            /**
             * Schemaversion
             * @description Schema version the document was saved with.
             */
            schemaVersion: string;
            source: components["schemas"]["VersionSource"];
            /** Versionnumber */
            versionNumber: number;
        };
        /**
         * Wall
         * @description A straight wall segment along its centreline.
         */
        Wall: {
            end: components["schemas"]["Point"];
            /**
             * Heightmm
             * @description Overrides the floor height when set.
             */
            heightMm?: number | null;
            /** Id */
            id: string;
            kind: components["schemas"]["WallKind"];
            /**
             * Loadbearing
             * @default false
             */
            loadBearing: boolean;
            start: components["schemas"]["Point"];
            /** Thicknessmm */
            thicknessMm: number;
        };
        /**
         * WallEnd
         * @enum {string}
         */
        WallEnd: "start" | "end";
        /** WallGeometry */
        WallGeometry: {
            /** Angledeg */
            angleDeg: number;
            /** Facesoutside */
            facesOutside: boolean;
            /** Footprint */
            footprint: components["schemas"]["Point"][];
            /** Heightmm */
            heightMm: number;
            /** Id */
            id: string;
            /** Junctions */
            junctions: components["schemas"]["WallJunction"][];
            kind: components["schemas"]["WallKind"];
            /** Leftroomids */
            leftRoomIds: string[];
            /** Lengthmm */
            lengthMm: number;
            /** Openingids */
            openingIds: string[];
            /** Rightroomids */
            rightRoomIds: string[];
            /** Shared */
            shared: boolean;
            /** Thicknessmm */
            thicknessMm: number;
        };
        /** WallJunction */
        WallJunction: {
            at: components["schemas"]["Point"];
            /**
             * Atend
             * @description 'start' or 'end' of this wall, or null if mid-wall.
             */
            atEnd: string | null;
            kind: components["schemas"]["JunctionKind"];
            /** Wallid */
            wallId: string;
        };
        /**
         * WallKind
         * @enum {string}
         */
        WallKind: "exterior" | "interior" | "parapet";
        /**
         * WallSide
         * @description Side of a wall when walking from its start to its end.
         * @enum {string}
         */
        WallSide: "left" | "right";
        /**
         * WindowOperation
         * @enum {string}
         */
        WindowOperation: "casement" | "sliding" | "fixed" | "louvered";
        /** WindowSpec */
        WindowSpec: {
            /** @default casement */
            operation: components["schemas"]["WindowOperation"];
        };
    };
    responses: never;
    parameters: never;
    requestBodies: never;
    headers: never;
    pathItems: never;
};
export type $defs = Record<string, never>;
export interface operations {
    login_api_v1_auth_login_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["LoginRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    logout_api_v1_auth_logout_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["LogoutRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    logout_all_api_v1_auth_logout_all_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    confirm_password_reset_api_v1_auth_password_reset_confirm_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PasswordResetConfirm"];
            };
        };
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    request_password_reset_api_v1_auth_password_reset_request_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PasswordResetRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    refresh_api_v1_auth_refresh_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RefreshRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TokenPair"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    register_api_v1_auth_register_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RegisterRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    send_message_api_v1_contact_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ContactRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ContactAccepted"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    normalize_route_api_v1_generation_normalize_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["NormalizeRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Programme"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    analyze_design_route_api_v1_geometry_analyze_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["DesignAnalysisIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DesignAnalysis"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    apply_operations_route_api_v1_geometry_operations_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["OperationsIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OperationResult"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    build_plot_shape_api_v1_geometry_plot_shape_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PlotShapeIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PlotShapeOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_rules_api_v1_geometry_rules_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RulesOut"];
                };
            };
        };
    };
    analyze_site_route_api_v1_geometry_site_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SiteAnalysisIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SiteAnalysis"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    health_api_v1_health_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HealthResponse"];
                };
            };
        };
    };
    ready_api_v1_health_ready_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ReadinessResponse"];
                };
            };
        };
    };
    get_me_api_v1_me_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["UserOut"];
                };
            };
        };
    };
    update_me_api_v1_me_patch: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["UpdateProfileRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["UserOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    change_password_api_v1_me_password_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ChangePasswordRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_projects_api_v1_projects_get: {
        parameters: {
            query?: {
                limit?: number;
                offset?: number;
                /** @description Search name and description */
                q?: string | null;
                sort?: components["schemas"]["ProjectSort"];
                status?: components["schemas"]["ProjectStatus"] | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Page_ProjectOut_"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_project_api_v1_projects_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ProjectCreate"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProjectOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_project_api_v1_projects__project_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProjectOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_project_api_v1_projects__project_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_project_api_v1_projects__project_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ProjectUpdate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProjectOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    duplicate_project_api_v1_projects__project_id__duplicate_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ProjectDuplicate"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProjectOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_floors_api_v1_projects__project_id__floors_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["FloorsOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    put_floors_api_v1_projects__project_id__floors_put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["FloorsIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["FloorsOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_requirements_api_v1_projects__project_id__requirements_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RequirementsOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    put_requirements_api_v1_projects__project_id__requirements_put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RequirementsIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RequirementsOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_site_api_v1_projects__project_id__site_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SiteOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    put_site_api_v1_projects__project_id__site_put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SiteIn"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SiteOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    project_site_analysis_api_v1_projects__project_id__site_analysis_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SiteAnalysis"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_versions_api_v1_projects__project_id__versions_get: {
        parameters: {
            query?: {
                limit?: number;
                offset?: number;
            };
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Page_VersionSummary_"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_version_api_v1_projects__project_id__versions_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["VersionCreate"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["VersionSummary"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_version_api_v1_projects__project_id__versions__version_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                version_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["VersionOut"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    project_version_analysis_api_v1_projects__project_id__versions__version_id__analysis_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                version_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DesignAnalysis"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    project_version_analysis_with_options_api_v1_projects__project_id__versions__version_id__analysis_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                version_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["Body_project_version_analysis_with_options_api_v1_projects__project_id__versions__version_id__analysis_post"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DesignAnalysis"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    restore_version_api_v1_projects__project_id__versions__version_id__restore_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                version_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["VersionRestore"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["VersionSummary"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
}

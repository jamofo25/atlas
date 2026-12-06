/**
 * @NApiVersion 2.1
 * @NScriptType Restlet
 * @NModuleScope SameAccount
 */

/**
 * ZY | Lookup RL
 *
 * Purpose
 * -------
 * Backend for the browser app served by zy_sl_xyz_app.js, and for inbound calls that need a
 * synchronous answer. Routes by the action property and always answers with
 * { success: true, data } or { success: false, message }.
 *
 * Flow
 * ----
 * get   - params.action: getRecordList | getRecord
 * post  - body.action:   getRecordList | getRecord
 * Helpers throw short string messages; the entry point catches once and converts them.
 *
 * Script Parameters
 * -----------------
 * custscript_zy_xyz_search   (List/Record - Saved Search)
 *     Record list search. Columns must be labeled: internal_id, name.
 */
define(['N/record', 'N/runtime', 'SuiteScripts/Zypheryon/CommonFunctions/zy_common_functions'],
    (record, runtime, zypheryonFunctions) => {

    const PARAM_SEARCH = 'custscript_zy_xyz_search';

    // ------------------------------------------------------------------
    // Action helpers (throw short strings, never return a failure shape)
    // ------------------------------------------------------------------

    /**
     * Returns the saved search rows, optionally filtered by name.
     * @param {Object} payload - request params or body
     * @returns {{success: boolean, data: Array}}
     */
    const getRecordList = (payload) => {
        const searchId = runtime.getCurrentScript().getParameter({ name: PARAM_SEARCH });
        if (zypheryonFunctions.isNullOrEmpty(searchId)) {
            throw 'Server configuration error - contact your administrator';
        }

        const filters = zypheryonFunctions.isNullOrEmpty(payload.name)
            ? []
            : [{ Name: 'name', Operator: 'contains', Values: payload.name }];
        const results = zypheryonFunctions.getSavedSearchData(searchId, filters);

        log.audit('RECORD_LIST_REQUEST', { name: payload.name, rows: results.length });
        return { success: true, data: results };
    };

    /**
     * Returns one record summary.
     * @param {Object} payload - request params or body (recordId required)
     * @returns {{success: boolean, data: Object}}
     */
    const getRecord = (payload) => {
        if (zypheryonFunctions.isNullOrEmpty(payload.recordId)) {
            throw 'Missing record ID';
        }

        const rec = record.load({ type: record.Type.CUSTOMER, id: Number(payload.recordId), isDynamic: false });
        return { success: true, data: { id: payload.recordId, name: rec.getValue({ fieldId: 'companyname' }) } };
    };

    // ------------------------------------------------------------------
    // Router
    // ------------------------------------------------------------------

    /**
     * Routes the request to one helper per action.
     * @param {Object} payload - request params or body
     * @returns {Object} the helper result
     */
    const route = (payload) => {
        if (zypheryonFunctions.isNullOrEmpty(payload.action)) {
            throw 'Unrecognized action - verify request parameters';
        }

        switch (payload.action) {
            case 'getRecordList': return getRecordList(payload);
            case 'getRecord': return getRecord(payload);
            default: throw 'Unrecognized action - verify request parameters';
        }
    };

    /**
     * Single catch point: converts thrown strings and errors to the failure shape.
     * @param {Object} payload - request params or body
     * @returns {{success: boolean, data: *, message: string}}
     */
    const handle = (payload) => {
        try {
            return route(payload || {});
        } catch (e) {
            log.error('RESTLET_ERROR', { error: e, params: payload });
            return { success: false, message: e.message || e };
        }
    };

    /**
     * @param {Object} requestParams - Parameters from HTTP request URL; parameters passed as an Object (for all supported content types)
     * @returns {Object} { success, data } or { success, message }
     */
    const get = (requestParams) => handle(requestParams);

    /**
     * @param {Object} requestBody - Parsed JSON body of the request
     * @returns {Object} { success, data } or { success, message }
     */
    const post = (requestBody) => handle(requestBody);

    return { get, post };
});
